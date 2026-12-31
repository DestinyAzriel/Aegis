import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../demo/demo_fixtures.dart';
import '../models/aegis_failure.dart';
import '../models/simple_recovery_models.dart';
import '../services/demo_mode.dart';
import 'forensic_providers.dart';

export 'forensic_providers.dart' show apiServiceProvider;

// Navigation & Mode State (3-step v3 Simple Mode)
enum AppMode { simple, professional }
enum SimpleStep { chooseLocation, scanAndReview, recover }

final appModeProvider = StateProvider<AppMode>((ref) => AppMode.simple);
final simpleStepProvider = StateProvider<SimpleStep>((ref) => SimpleStep.chooseLocation);

// Selection state on Screen 1 (Choose)
final selectedLocationProvider = StateProvider<LocationItem?>((ref) => null);
final selectedCategoriesProvider = StateProvider<Set<String>>(
  (ref) => {'photos', 'videos', 'documents', 'audio', 'archives'},
);

// Filter & view state on Screen 2 (Scan & review)
final scanFilterCategoryProvider = StateProvider<String>((ref) => 'all');
final onlyLikelyRecoverableProvider = StateProvider<bool>((ref) => true);
final hideDuplicatesFragmentsProvider = StateProvider<bool>((ref) => true);
final includeExistingProvider = StateProvider<bool>((ref) => false);
final scanSearchQueryProvider = StateProvider<String>((ref) => '');
final scanViewGridProvider = StateProvider<bool>((ref) => true);

// Locations Provider: Pure live data in production; isolated demo fixtures ONLY if explicitly enabled
final locationsProvider = FutureProvider<List<LocationItem>>((ref) async {
  final api = ref.watch(apiServiceProvider);
  try {
    final response = await api.client.get('/api/locations');
    if (response.statusCode == 200) {
      final list = response.data as List<dynamic>;
      return list.map((e) => LocationItem.fromJson(e as Map<String, dynamic>)).toList();
    }
  } catch (e) {
    if (DemoModeConfig.isDemo) {
      return DemoFixtures.demoLocations;
    }
    // Propagate plain-language failure to UI
    throw AegisFailure.fromError(e);
  }
  return const [];
});

// Active Recovery State (Screen 2 & 3)
final activeRecoveryIdProvider = StateProvider<String?>((ref) => null);

final recoveryStatusProvider = StateProvider<RecoveryStatus?>((ref) => null);

final recoveryItemsProvider = StateProvider<List<RecoveredFileItem>>((ref) => []);

final recoveryItemsMetaProvider = StateProvider<RecoveryItemsMeta?>((ref) => null);

// Selected files for restoration (Screen 3)
final selectedItemIdsProvider = StateProvider<Set<String>>((ref) => {});

// Active item inspected in preview panel
final previewItemProvider = StateProvider<RecoveredFileItem?>((ref) => null);

// Destination Validation State (Screen 3)
final destinationPathProvider = StateProvider<String?>((ref) => null);

final destinationValidationProvider = StateProvider<DestinationValidation?>((ref) => null);

// Final Restore Results (Screen 4)
final restoreResultsProvider = StateProvider<Map<String, dynamic>?>((ref) => null);
