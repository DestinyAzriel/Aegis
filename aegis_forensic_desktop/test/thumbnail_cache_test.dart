import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';
import 'package:aegis_forensic_desktop/services/thumbnail_cache.dart';

void main() {
  group('ThumbnailCache LRU and Memory Bound Tests (ISSUE-026)', () {
    late ThumbnailCache cache;

    setUp(() {
      cache = ThumbnailCache.instance;
      cache.clear();
      cache.maxEntries = 500;
      cache.maxBytes = 50 * 1024 * 1024;
    });

    tearDown(() {
      cache.clear();
      cache.maxEntries = 500;
      cache.maxBytes = 50 * 1024 * 1024;
    });

    test('stores and retrieves thumbnail bytes correctly', () {
      final sampleBytes = Uint8List.fromList([1, 2, 3, 4, 5]);
      cache.put('item_1', sampleBytes);

      expect(cache.entryCount, equals(1));
      expect(cache.currentBytes, equals(5));
      expect(cache.get('item_1'), equals(sampleBytes));
    });

    test('LRU eviction by count: evicts oldest item when maxEntries is exceeded', () {
      cache.maxEntries = 3;

      cache.put('item_1', Uint8List.fromList([1]));
      cache.put('item_2', Uint8List.fromList([2]));
      cache.put('item_3', Uint8List.fromList([3]));

      expect(cache.entryCount, equals(3));
      expect(cache.get('item_1'), isNotNull);
      expect(cache.get('item_2'), isNotNull);
      expect(cache.get('item_3'), isNotNull);

      // Inserting 4th item should evict oldest (item_1 was refreshed when get was called, so item_2 is oldest!)
      // Let's reset order to verify exact eviction
      cache.clear();
      cache.put('item_a', Uint8List.fromList([10]));
      cache.put('item_b', Uint8List.fromList([20]));
      cache.put('item_c', Uint8List.fromList([30]));

      // item_a is oldest
      cache.put('item_d', Uint8List.fromList([40]));

      expect(cache.entryCount, equals(3));
      expect(cache.get('item_a'), isNull, reason: 'Oldest item_a should have been evicted');
      expect(cache.get('item_b'), isNotNull);
      expect(cache.get('item_c'), isNotNull);
      expect(cache.get('item_d'), isNotNull);
    });

    test('LRU recency refresh: get() refreshes position and protects from eviction', () {
      cache.maxEntries = 3;

      cache.put('item_a', Uint8List.fromList([10]));
      cache.put('item_b', Uint8List.fromList([20]));
      cache.put('item_c', Uint8List.fromList([30]));

      // Access item_a: this moves item_a to the end (most recent), making item_b the oldest!
      final fetched = cache.get('item_a');
      expect(fetched, isNotNull);

      // Add item_d: item_b should be evicted, NOT item_a
      cache.put('item_d', Uint8List.fromList([40]));

      expect(cache.entryCount, equals(3));
      expect(cache.get('item_a'), isNotNull, reason: 'Recently accessed item_a should remain cached');
      expect(cache.get('item_b'), isNull, reason: 'Oldest unaccessed item_b should be evicted');
      expect(cache.get('item_c'), isNotNull);
      expect(cache.get('item_d'), isNotNull);
    });

    test('Byte capacity eviction: evicts oldest items when maxBytes is exceeded', () {
      cache.maxBytes = 100; // 100 bytes budget

      final chunk40 = Uint8List(40);
      cache.put('item_1', chunk40);
      cache.put('item_2', chunk40);

      expect(cache.currentBytes, equals(80));
      expect(cache.entryCount, equals(2));

      // Adding 40 bytes will bring total to 120 > 100; must evict item_1
      final chunk40b = Uint8List(40);
      cache.put('item_3', chunk40b);

      expect(cache.currentBytes, equals(80)); // item_2 (40) + item_3 (40) = 80 <= 100
      expect(cache.entryCount, equals(2));
      expect(cache.get('item_1'), isNull, reason: 'item_1 evicted to stay under byte budget');
      expect(cache.get('item_2'), isNotNull);
      expect(cache.get('item_3'), isNotNull);
    });

    test('Updating existing item recalculates currentBytes accurately', () {
      cache.put('item_1', Uint8List(30));
      expect(cache.currentBytes, equals(30));

      // Overwrite with 50 bytes
      cache.put('item_1', Uint8List(50));
      expect(cache.currentBytes, equals(50));
      expect(cache.entryCount, equals(1));
    });

    test('clear() resets both entryCount and currentBytes to 0', () {
      cache.put('item_1', Uint8List(100));
      cache.put('item_2', Uint8List(200));
      expect(cache.entryCount, equals(2));
      expect(cache.currentBytes, equals(300));

      cache.clear();
      expect(cache.entryCount, equals(0));
      expect(cache.currentBytes, equals(0));
      expect(cache.get('item_1'), isNull);
    });
  });
}
