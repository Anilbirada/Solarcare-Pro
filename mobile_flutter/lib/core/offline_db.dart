import 'dart:convert';
import 'package:path/path.dart';
import 'package:sqflite/sqflite.dart';

import 'api_client.dart';

/// Local SQLite offline database for field workers operating in low-signal solar farms.
class OfflineDb {
  Database? _db;

  Future<Database> get database async {
    if (_db != null) return _db!;
    final dbPath = join(await getDatabasesPath(), 'solarcare_pro_offline.db');
    _db = await openDatabase(
      dbPath,
      version: 1,
      onCreate: (db, version) async {
        await db.execute('''
          CREATE TABLE offline_queue (
            operation_id TEXT PRIMARY KEY,
            entity_type TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            last_error TEXT,
            created_at TEXT NOT NULL
          )
        ''');
        await db.execute('''
          CREATE TABLE cached_jobs (
            job_id INTEGER PRIMARY KEY,
            data_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
          )
        ''');
      },
    );
    return _db!;
  }

  Future<void> enqueueOperation(String entityType, Map<String, dynamic> payload) async {
    final db = await database;
    final opId = 'mob_${DateTime.now().millisecondsSinceEpoch}_${entityType}';
    await db.insert(
      'offline_queue',
      {
        'operation_id': opId,
        'entity_type': entityType,
        'payload_json': jsonEncode(payload),
        'status': 'pending',
        'created_at': DateTime.now().toIso8601String(),
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<int> pendingCount() async {
    final db = await database;
    final rows = await db.rawQuery('SELECT COUNT(*) as c FROM offline_queue');
    return Sqflite.firstIntValue(rows) ?? 0;
  }

  Future<int> syncPending(ApiClient api) async {
    final db = await database;
    final rows = await db.query('offline_queue', orderBy: 'created_at ASC');
    if (rows.isEmpty) return 0;

    final ops = rows
        .map((r) => {
              'operation_id': r['operation_id'],
              'entity_type': r['entity_type'],
              'payload': jsonDecode(r['payload_json'] as String),
            })
        .toList();

    final res = await api.post('/api/v1/sync/batch', body: {'operations': ops});
    final results = List<Map<String, dynamic>>.from(res['results'] ?? []);
    int synced = 0;
    for (final item in results) {
      final st = item['status'];
      if (st == 'synced' || st == 'duplicate_skipped' || st == 'merged') {
        await db.delete('offline_queue', where: 'operation_id = ?', whereArgs: [item['operation_id']]);
        synced++;
      } else {
        await db.update(
          'offline_queue',
          {'status': 'failed', 'last_error': item['error']?.toString()},
          where: 'operation_id = ?',
          whereArgs: [item['operation_id']],
        );
      }
    }
    return synced;
  }
}
