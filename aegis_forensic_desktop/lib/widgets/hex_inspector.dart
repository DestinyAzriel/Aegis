import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../providers/forensic_providers.dart';

class HexInspector extends ConsumerStatefulWidget {
  final String deviceId;
  final int initialOffset;
  
  const HexInspector({
    super.key,
    required this.deviceId,
    this.initialOffset = 0,
  });

  @override
  ConsumerState<HexInspector> createState() => _HexInspectorState();
}

class _HexInspectorState extends ConsumerState<HexInspector> {
  late int _currentOffset;
  final int _pageSize = 512;

  @override
  void initState() {
    super.initState();
    _currentOffset = widget.initialOffset;
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      height: 500,
      decoration: BoxDecoration(
        color: Colors.black,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: ForensicTheme.border),
      ),
      child: Column(
        children: [
          _buildHeader(),
          Expanded(child: _buildHexContent()),
          _buildFooter(),
        ],
      ),
    );
  }

  Widget _buildHeader() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: ForensicTheme.border)),
      ),
      child: Row(
        children: [
          const Icon(Icons.reorder, color: ForensicTheme.primary, size: 16),
          const SizedBox(width: 12),
          Text('SECTOR INSPECTOR', style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.bold, letterSpacing: 1.5)),
          const Spacer(),
          Text('OFFSET: 0x${_currentOffset.toRadixString(16).toUpperCase()}', 
            style: const TextStyle(color: ForensicTheme.primary, fontSize: 10, fontFamily: 'JetBrains Mono')),
        ],
      ),
    );
  }

  Widget _buildHexContent() {
    return FutureBuilder<Map<String, dynamic>?>(
      future: ref.read(apiServiceProvider).readDeviceHex(widget.deviceId, offset: _currentOffset, length: _pageSize),
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator(color: ForensicTheme.primary));
        }
        if (!snapshot.hasData || snapshot.data == null) {
          return const Center(child: Text('ACCESS DENIED / READ ERROR', style: TextStyle(color: ForensicTheme.accent, fontSize: 10)));
        }

        final hex = snapshot.data!['hex'] as String;
        final ascii = snapshot.data!['ascii'] as String;

        return SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Offset column
              _buildOffsetColumn(),
              const SizedBox(width: 16),
              // Hex column
              Expanded(
                flex: 3,
                child: Text(hex, style: const TextStyle(color: Color(0xFF00FF00), fontFamily: 'JetBrains Mono', fontSize: 11, height: 1.5)),
              ),
              const SizedBox(width: 16),
              // ASCII column
              Expanded(
                flex: 1,
                child: Text(ascii, style: const TextStyle(color: ForensicTheme.textSecondary, fontFamily: 'JetBrains Mono', fontSize: 11, height: 1.5)),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildOffsetColumn() {
    final List<String> offsets = [];
    for (int i = 0; i < _pageSize; i += 16) {
      offsets.add((_currentOffset + i).toRadixString(16).toUpperCase().padLeft(8, '0'));
    }
    return Text(offsets.join('\n'), style: const TextStyle(color: ForensicTheme.textSecondary, fontFamily: 'JetBrains Mono', fontSize: 11, height: 1.5));
  }

  Widget _buildFooter() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      decoration: const BoxDecoration(
        border: Border(top: BorderSide(color: ForensicTheme.border)),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Row(
            children: [
              _buildNavButton(Icons.keyboard_double_arrow_left, -_pageSize * 10, 'Jump -5KB'),
              _buildNavButton(Icons.chevron_left, -_pageSize, 'Prev Page'),
              const SizedBox(width: 12),
              _buildNavButton(Icons.chevron_right, _pageSize, 'Next Page'),
              _buildNavButton(Icons.keyboard_double_arrow_right, _pageSize * 10, 'Jump +5KB'),
            ],
          ),
          Text('BLOCK SIZE: $_pageSize B', style: const TextStyle(color: ForensicTheme.textSecondary, fontSize: 9)),
        ],
      ),
    );
  }

  Widget _buildNavButton(IconData icon, int delta, String tooltip) {
    return IconButton(
      icon: Icon(icon, color: ForensicTheme.primary, size: 18),
      tooltip: tooltip,
      onPressed: () {
        setState(() {
          _currentOffset = (_currentOffset + delta).clamp(0, 1024 * 1024 * 1024 * 1024); // 1TB limit for now
        });
      },
    );
  }
}
