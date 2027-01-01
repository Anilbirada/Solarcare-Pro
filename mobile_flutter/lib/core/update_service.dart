import 'api_client.dart';

/// Enterprise Automatic Update Service for SolarCare Pro (Flutter + Shorebird compatible).
/// Never interrupts active attendance, production, QCI, or payroll transactions.
class UpdateCheckResult {
  UpdateCheckResult({
    required this.updateAvailable,
    required this.isMandatory,
    required this.releaseType,
    required this.latestVersionName,
    required this.latestVersionCode,
    required this.latestPatchNumber,
    required this.releaseNotes,
    this.downloadUrl,
  });

  final bool updateAvailable;
  final bool isMandatory;
  final String? releaseType; // ota_patch, recommended_full, mandatory_security
  final String latestVersionName;
  final int latestVersionCode;
  final int latestPatchNumber;
  final String releaseNotes;
  final String? downloadUrl;
}

class UpdateService {
  UpdateService(this.api);
  final ApiClient api;

  static const String currentVersionName = '2.0.0';
  static const int currentVersionCode = 2;
  static const int currentPatchNumber = 0;

  Future<UpdateCheckResult> checkForUpdates({String channel = 'production'}) async {
    final res = await api.get('/api/v1/updates/check', query: {
      'platform': 'android',
      'channel': channel,
      'version_code': currentVersionCode,
      'patch_number': currentPatchNumber,
    });

    final latest = res['latest_release'] as Map<String, dynamic>?;
    return UpdateCheckResult(
      updateAvailable: res['update_available'] == true,
      isMandatory: res['is_mandatory'] == true,
      releaseType: res['release_type'] as String?,
      latestVersionName: latest?['version_name']?.toString() ?? currentVersionName,
      latestVersionCode: (latest?['version_code'] as num?)?.toInt() ?? currentVersionCode,
      latestPatchNumber: (latest?['patch_number'] as num?)?.toInt() ?? currentPatchNumber,
      releaseNotes: latest?['release_notes']?.toString() ?? '',
      downloadUrl: latest?['download_url']?.toString(),
    );
  }
}
