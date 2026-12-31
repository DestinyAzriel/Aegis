import 'dart:collection';
import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'api_service.dart';

/// In-memory bounded LRU cache for rendered thumbnail image bytes.
/// Enforces both maximum item count and total byte budget to maintain
/// the platform's <= 1.5 GB memory ceiling ([ISSUE-026]).
class ThumbnailCache {
  ThumbnailCache._();
  static final ThumbnailCache instance = ThumbnailCache._();

  /// Maximum number of thumbnails retained in memory.
  int maxEntries = 500;

  /// Maximum memory consumption (default: 50 MB).
  int maxBytes = 50 * 1024 * 1024;

  final LinkedHashMap<String, Uint8List> _cache = LinkedHashMap<String, Uint8List>();
  final Map<String, Future<Uint8List?>> _inFlight = {};
  int _currentBytes = 0;

  /// Current number of items in cache.
  int get entryCount => _cache.length;

  /// Current memory consumption in bytes.
  int get currentBytes => _currentBytes;

  /// Retrieve thumbnail bytes from cache, marking the item as most recently used.
  Uint8List? get(String itemId) {
    final bytes = _cache.remove(itemId);
    if (bytes != null) {
      _cache[itemId] = bytes; // Move to most recently used (end of map)
    }
    return bytes;
  }

  /// Store thumbnail bytes, evicting the least-recently used items if limits are exceeded.
  void put(String itemId, Uint8List bytes) {
    if (_cache.containsKey(itemId)) {
      final old = _cache.remove(itemId)!;
      _currentBytes -= old.lengthInBytes;
    }

    _cache[itemId] = bytes;
    _currentBytes += bytes.lengthInBytes;

    _evictIfNeeded();
  }

  void _evictIfNeeded() {
    while (_cache.length > maxEntries || (_currentBytes > maxBytes && _cache.isNotEmpty)) {
      final oldestKey = _cache.keys.first;
      final removed = _cache.remove(oldestKey);
      if (removed != null) {
        _currentBytes -= removed.lengthInBytes;
      }
    }
  }

  /// Reset the cache and free all memory buffers.
  void clear() {
    _cache.clear();
    _inFlight.clear();
    _currentBytes = 0;
  }

  /// Fetch thumbnail bytes from the backend with memory caching and in-flight request deduplication.
  Future<Uint8List?> getOrFetch({
    required ForensicApiService api,
    required String recoveryId,
    required String itemId,
    int size = 128,
  }) async {
    final cached = get(itemId);
    if (cached != null) {
      return cached;
    }

    if (_inFlight.containsKey(itemId)) {
      return _inFlight[itemId];
    }

    final future = _fetch(
      api: api,
      recoveryId: recoveryId,
      itemId: itemId,
      size: size,
    );
    _inFlight[itemId] = future;

    try {
      final result = await future;
      return result;
    } finally {
      _inFlight.remove(itemId);
    }
  }

  Future<Uint8List?> _fetch({
    required ForensicApiService api,
    required String recoveryId,
    required String itemId,
    required int size,
  }) async {
    try {
      final response = await api.client.get<List<int>>(
        '/api/recoveries/$recoveryId/items/$itemId/thumbnail?size=$size',
        options: Options(responseType: ResponseType.bytes),
      );

      if (response.statusCode == 200 && response.data != null && response.data!.isNotEmpty) {
        final bytes = Uint8List.fromList(response.data!);
        // Guard against 1x1 transparent PNG fallback if we want to show generic icon instead
        if (bytes.length > 100) {
          put(itemId, bytes);
          return bytes;
        }
      }
    } catch (e) {
      debugPrint('Thumbnail fetch error for item $itemId: $e');
    }
    return null;
  }
}
