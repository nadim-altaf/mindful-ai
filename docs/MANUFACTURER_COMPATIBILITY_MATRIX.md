# Android Manufacturer Compatibility Matrix

Date: 2026-11-03

| Manufacturer/environment | Model | Android/API | UsageStats | Overlay | Background sync | Battery behavior | Result |
|---|---|---:|---|---|---|---|---|
| Google Pixel / stock Android | Not available | Not available | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| Samsung One UI | Not available | Not available | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| Xiaomi HyperOS | Not available | Not available | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| OnePlus OxygenOS | Not available | Not available | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| Other Android environment | Not available | Not available | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |

Known likely areas requiring device evidence, not assumptions:

- OEM battery managers may delay WorkManager execution.
- Usage Access and Accessibility settings can have OEM-specific wording.
- Overlay behavior can vary with Android security patches and permission state.
- Reboot behavior must be measured rather than inferred from source.

This matrix intentionally contains no compatibility claims.
