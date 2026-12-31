import 'package:flutter_riverpod/flutter_riverpod.dart';

enum ForensicView {
  dashboard,
  scans,
  artifacts,
  audit,
  settings,
}

final navigationProvider = StateProvider<ForensicView>((ref) => ForensicView.dashboard);
