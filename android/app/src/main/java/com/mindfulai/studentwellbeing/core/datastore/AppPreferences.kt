package com.mindfulai.studentwellbeing.core.datastore

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.first
import java.io.IOException
import javax.inject.Inject
import javax.inject.Singleton

private val Context.appPreferencesDataStore: DataStore<Preferences> by preferencesDataStore(name = "mindful_preferences")

@Singleton
class AppPreferences @Inject constructor(
    @ApplicationContext private val context: Context
) {
    companion object {
        val KEY_ACTIVE_MODE = stringPreferencesKey("active_guardian_mode")
        val KEY_STRICT_MODE = booleanPreferencesKey("strict_mode_enabled")
        val KEY_DEFAULT_LIMIT_MINUTES = intPreferencesKey("default_limit_minutes")
        val KEY_API_BASE_URL_OVERRIDE = stringPreferencesKey("api_base_url_override")
        val KEY_CONSENT_GIVEN = booleanPreferencesKey("consent_given")
        private val KEY_DEVICE_USAGE_CONSENT_GENERATION = longPreferencesKey("device_usage_consent_generation")
        private fun consentKey(purpose: ConsentPurpose) = booleanPreferencesKey("consent_${purpose.wireValue}")
    }

    val activeModeFlow: Flow<String> = context.appPreferencesDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { preferences -> preferences[KEY_ACTIVE_MODE] ?: "OFF" }

    val strictModeFlow: Flow<Boolean> = context.appPreferencesDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { preferences -> preferences[KEY_STRICT_MODE] ?: false }

    val defaultLimitMinutesFlow: Flow<Int> = context.appPreferencesDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { preferences -> preferences[KEY_DEFAULT_LIMIT_MINUTES] ?: 60 }

    val apiBaseUrlOverrideFlow: Flow<String?> = context.appPreferencesDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { preferences -> preferences[KEY_API_BASE_URL_OVERRIDE] }

    val consentChoicesFlow: Flow<ConsentChoices> = context.appPreferencesDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { preferences ->
            ConsentPurpose.values().associateWith { purpose -> preferences[consentKey(purpose)] ?: false }
        }

    suspend fun setActiveMode(mode: String) {
        context.appPreferencesDataStore.edit { preferences ->
            preferences[KEY_ACTIVE_MODE] = mode
        }
    }

    suspend fun setStrictMode(enabled: Boolean) {
        context.appPreferencesDataStore.edit { preferences ->
            preferences[KEY_STRICT_MODE] = enabled
        }
    }

    suspend fun setDefaultLimitMinutes(minutes: Int) {
        context.appPreferencesDataStore.edit { preferences ->
            preferences[KEY_DEFAULT_LIMIT_MINUTES] = minutes
        }
    }

    suspend fun setApiBaseUrlOverride(url: String?) {
        context.appPreferencesDataStore.edit { preferences ->
            if (url.isNullOrBlank()) {
                preferences.remove(KEY_API_BASE_URL_OVERRIDE)
            } else {
                preferences[KEY_API_BASE_URL_OVERRIDE] = url
            }
        }
    }

    suspend fun setConsentChoices(choices: ConsentChoices) {
        context.appPreferencesDataStore.edit { preferences ->
            ConsentPurpose.values().forEach { purpose ->
                preferences[consentKey(purpose)] = choices[purpose] == true
            }
        }
    }

    suspend fun deviceUsageConsentGeneration(): Long = context.appPreferencesDataStore.data
        .map { preferences -> preferences[KEY_DEVICE_USAGE_CONSENT_GENERATION] ?: 0L }
        .first()

    suspend fun advanceDeviceUsageConsentGeneration() {
        context.appPreferencesDataStore.edit { preferences ->
            preferences[KEY_DEVICE_USAGE_CONSENT_GENERATION] =
                (preferences[KEY_DEVICE_USAGE_CONSENT_GENERATION] ?: 0L) + 1L
        }
    }
}
