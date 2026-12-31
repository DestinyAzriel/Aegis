import '../models/simple_recovery_models.dart';

/// Isolated fixtures for AegisRecover demo mode.
/// These fixtures are isolated from production code and are only
/// consumed when `DemoModeConfig.isDemo` is active.
class DemoFixtures {
  const DemoFixtures._();

  static const List<LocationItem> demoLocations = [
    LocationItem(
      id: 'demo_media_folder',
      type: LocationType.customFolder,
      displayName: 'Synthetic Demo Media',
      subtitle: r'D:\tmp\aegis_demo_media',
      sizeBytes: 4 * 1024 * 1024 * 1024,
      freeBytes: 2 * 1024 * 1024 * 1024,
      isRemovable: false,
    ),
  ];
}
