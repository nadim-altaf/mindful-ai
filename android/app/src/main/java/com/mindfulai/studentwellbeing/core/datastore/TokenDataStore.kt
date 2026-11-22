package com.mindfulai.studentwellbeing.core.datastore

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.transform
import kotlinx.coroutines.CancellationException
import java.io.IOException
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.SecretKey
import javax.inject.Inject
import javax.inject.Singleton

private val Context.tokenDataStore: DataStore<Preferences> by preferencesDataStore(name = "mindful_tokens")

@Singleton
class TokenDataStore @Inject constructor(
    @ApplicationContext private val context: Context
) {
    companion object {
        val KEY_ACCESS_TOKEN = stringPreferencesKey("access_token")
        val KEY_REFRESH_TOKEN = stringPreferencesKey("refresh_token")
        val KEY_ROLE = stringPreferencesKey("role")
        val KEY_USER_EMAIL = stringPreferencesKey("user_email")
        private const val KEY_ALIAS = "mindful_ai_auth_tokens_v1"
        private const val TRANSFORMATION = "AES/GCM/NoPadding"
        private const val ENCRYPTED_PREFIX = "enc:v1:"
    }

    val accessTokenFlow: Flow<String?> = context.tokenDataStore.data
        .transform { preferences -> emit(readAndMigrate(KEY_ACCESS_TOKEN, preferences[KEY_ACCESS_TOKEN])) }
        .catch { exception ->
            if (exception is IOException) emit(null) else throw exception
        }

    val refreshTokenFlow: Flow<String?> = context.tokenDataStore.data
        .transform { preferences -> emit(readAndMigrate(KEY_REFRESH_TOKEN, preferences[KEY_REFRESH_TOKEN])) }
        .catch { exception ->
            if (exception is IOException) emit(null) else throw exception
        }

    val userEmailFlow: Flow<String?> = context.tokenDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { preferences -> preferences[KEY_USER_EMAIL] }

    val userRoleFlow: Flow<String?> = context.tokenDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { preferences -> preferences[KEY_ROLE] }

    val isLoggedInFlow: Flow<Boolean> = accessTokenFlow.map { !it.isNullOrBlank() }

    suspend fun saveTokens(
        accessToken: String,
        refreshToken: String,
        role: String,
        email: String? = null
    ) {
        context.tokenDataStore.edit { preferences ->
            preferences[KEY_ACCESS_TOKEN] = encrypt(accessToken)
            preferences[KEY_REFRESH_TOKEN] = encrypt(refreshToken)
            preferences[KEY_ROLE] = role
            if (email != null) {
                preferences[KEY_USER_EMAIL] = email
            }
        }
    }

    suspend fun clearTokens() {
        context.tokenDataStore.edit { preferences ->
            preferences.remove(KEY_ACCESS_TOKEN)
            preferences.remove(KEY_REFRESH_TOKEN)
            preferences.remove(KEY_ROLE)
            preferences.remove(KEY_USER_EMAIL)
        }
    }

    private suspend fun readAndMigrate(key: androidx.datastore.preferences.core.Preferences.Key<String>, stored: String?): String? {
        if (stored.isNullOrBlank()) return stored
        return try {
            if (!stored.startsWith(ENCRYPTED_PREFIX)) {
                val ciphertext = encrypt(stored)
                context.tokenDataStore.edit { preferences ->
                    if (preferences[key] == stored) preferences[key] = ciphertext
                }
                stored
            } else {
                decrypt(stored.removePrefix(ENCRYPTED_PREFIX))
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (failure: IOException) {
            throw failure
        } catch (_: Exception) {
            // Corrupt ciphertext or a lost/invalidated Keystore key must fail
            // closed without crashing the app or returning plaintext tokens.
            discardUnreadableSession()
            null
        }
    }

    private suspend fun discardUnreadableSession() {
        context.tokenDataStore.edit { preferences ->
            preferences.remove(KEY_ACCESS_TOKEN)
            preferences.remove(KEY_REFRESH_TOKEN)
            preferences.remove(KEY_ROLE)
            preferences.remove(KEY_USER_EMAIL)
        }
        runCatching {
            KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.deleteEntry(KEY_ALIAS)
        }
    }

    private fun encrypt(plainText: String): String {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val iv = Base64.encodeToString(cipher.iv, Base64.NO_WRAP)
        val encrypted = Base64.encodeToString(cipher.doFinal(plainText.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
        return "$ENCRYPTED_PREFIX$iv:$encrypted"
    }

    private fun decrypt(payload: String): String {
        val parts = payload.split(':', limit = 2)
        require(parts.size == 2) { "Invalid encrypted token record" }
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(128, Base64.decode(parts[0], Base64.NO_WRAP)))
        return String(cipher.doFinal(Base64.decode(parts[1], Base64.NO_WRAP)), Charsets.UTF_8)
    }

    private fun getOrCreateKey(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(KEY_ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return generator.generateKey()
    }
}
