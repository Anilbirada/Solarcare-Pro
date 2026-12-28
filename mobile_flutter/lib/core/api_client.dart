import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class ApiClient {
  ApiClient({String baseUrl = const String.fromEnvironment('API_BASE_URL', defaultValue: 'https://solarcare-pro.onrender.com')})
      : _dio = Dio(BaseOptions(
          baseUrl: baseUrl,
          connectTimeout: const Duration(seconds: 12),
          receiveTimeout: const Duration(seconds: 15),
          headers: {'Content-Type': 'application/json'},
        )) {
    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
        final token = await _storage.read(key: _accessKey);
        if (token != null && token.isNotEmpty) {
          options.headers['Authorization'] = 'Bearer $token';
        }
        return handler.next(options);
      },
      onError: (error, handler) async {
        if (error.response?.statusCode == 401 && error.requestOptions.extra['retried'] != true) {
          final refreshed = await refreshTokens();
          if (refreshed) {
            final opts = error.requestOptions;
            opts.extra['retried'] = true;
            final token = await _storage.read(key: _accessKey);
            opts.headers['Authorization'] = 'Bearer $token';
            final response = await _dio.fetch(opts);
            return handler.resolve(response);
          }
        }
        return handler.next(error);
      },
    ));
  }

  static const _accessKey = 'solarcare_access_token';
  static const _refreshKey = 'solarcare_refresh_token';
  final Dio _dio;
  final FlutterSecureStorage _storage = const FlutterSecureStorage();

  Future<Map<String, dynamic>> login(String email, String password) async {
    final res = await _dio.post('/api/v1/auth/login', data: {'email': email, 'password': password});
    final data = Map<String, dynamic>.from(res.data);
    await _storage.write(key: _accessKey, value: data['access_token']);
    await _storage.write(key: _refreshKey, value: data['refresh_token']);
    return data;
  }

  Future<bool> refreshTokens() async {
    final rt = await _storage.read(key: _refreshKey);
    if (rt == null || rt.isEmpty) return false;
    try {
      final res = await _dio.post('/api/v1/auth/refresh', data: {'refresh_token': rt});
      final data = Map<String, dynamic>.from(res.data);
      await _storage.write(key: _accessKey, value: data['access_token']);
      await _storage.write(key: _refreshKey, value: data['refresh_token']);
      return true;
    } catch (_) {
      await logout();
      return false;
    }
  }

  Future<void> logout() async {
    await _storage.delete(key: _accessKey);
    await _storage.delete(key: _refreshKey);
  }

  Future<dynamic> get(String path, {Map<String, dynamic>? query}) async {
    final res = await _dio.get(path, queryParameters: query);
    return res.data;
  }

  Future<dynamic> post(String path, {Map<String, dynamic>? body}) async {
    final res = await _dio.post(path, data: body);
    return res.data;
  }

  Future<dynamic> patch(String path, {Map<String, dynamic>? body}) async {
    final res = await _dio.patch(path, data: body);
    return res.data;
  }
}
