import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../providers/pro_workspace_provider.dart';

enum _EvidenceSubView { table, gallery, timeline }
enum _InspectorTab { preview, hex, metadata, strings, provenance }

/// Evidence Workspace (Mockup 1): LazyTree + Virtualised Table + Multi-tab Inspector.
class ProEvidenceView extends ConsumerStatefulWidget {
  const ProEvidenceView({super.key});

  @override
  ConsumerState<ProEvidenceView> createState() => _ProEvidenceViewState();
}

class _ProEvidenceViewState extends ConsumerState<ProEvidenceView> {
  _EvidenceSubView _subView = _EvidenceSubView.table;
  _InspectorTab _inspectorTab = _InspectorTab.hex;
  String? _stateFilter;
  String? _recFilter;
  String? _selectedNodeId;
  final _searchCtrl = TextEditingController();
  final _offsetCtrl = TextEditingController(text: '0');
  final _hexSearchCtrl = TextEditingController();

  @override
  void dispose() {
    _searchCtrl.dispose();
    _offsetCtrl.dispose();
    _hexSearchCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final ws = ref.watch(proWorkspaceProvider);
    final role = ref.watch(proRoleProvider);
    final variant = ref.watch(proThemeVariantProvider);
    final colors = AegisTokens.professionalTokens(variant);
    final isAuditor = role == ProRole.auditor;

    if (ws.isDisconnected) {
      return AegisEmptyState(
        icon: LucideIcons.wifiOff,
        title: 'Disconnected from Aegis service',
        message: ws.error?.message ?? 'Check that the local backend is running.',
        actionLabel: 'Retry',
        onAction: () => ref.read(proWorkspaceProvider.notifier).loadCases(),
        isDark: variant != AegisThemeVariant.light,
      );
    }

    if (ws.activeCase == null) {
      return AegisEmptyState(
        icon: LucideIcons.folderSearch,
        title: 'No case opened',
        message: 'Open or create a forensic case to inspect evidence trees, files, and raw sectors.',
        actionLabel: 'Go to Cases',
        onAction: () => ref.read(proTabProvider.notifier).state = ProTab.cases,
        isDark: variant != AegisThemeVariant.light,
      );
    }

    return Row(
      children: [
        // 1. Left Evidence Tree
        SizedBox(
          width: 248,
          child: Container(
            decoration: BoxDecoration(
              color: colors.panel,
              border: Border(right: BorderSide(color: colors.border)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  child: Text(
                    'EVIDENCE',
                    style: ForensicTheme.uiText(
                      colors,
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: colors.textMuted,
                    ),
                  ),
                ),
                Divider(height: 1, color: colors.border),
                Expanded(
                  child: ws.treeNodes.isEmpty
                      ? Center(
                          child: Padding(
                            padding: const EdgeInsets.all(16),
                            child: Text(
                              'No scanned volumes yet.',
                              style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                            ),
                          ),
                        )
                      : ListView.builder(
                          itemCount: ws.treeNodes.length,
                          itemBuilder: (context, idx) {
                            final node = ws.treeNodes[idx];
                            final id = node['id'] as String? ?? '';
                            final isSelected = _selectedNodeId == id;
                            final isChild = node['parent_id'] != null;
                            final count = (node['count'] as num?)?.toInt() ?? 0;
                            return InkWell(
                              onTap: () {
                                setState(() => _selectedNodeId = isSelected ? null : id);
                                final cid = ws.activeCaseId;
                                if (cid != null) {
                                  ref.read(proWorkspaceProvider.notifier).queryArtifacts(
                                        cid,
                                        stateFilter: _stateFilter,
                                        recoverability: _recFilter,
                                        search: _searchCtrl.text.trim(),
                                      );
                                }
                              },
                              child: Container(
                                color: isSelected ? colors.selectedRow : Colors.transparent,
                                padding: EdgeInsets.only(
                                  left: isChild ? 24 : 12,
                                  right: 12,
                                  top: 7,
                                  bottom: 7,
                                ),
                                child: Row(
                                  children: [
                                    Icon(
                                      node['kind'] == 'volume'
                                          ? LucideIcons.hardDrive
                                          : (node['is_pseudo_branch'] == true
                                              ? LucideIcons.layers
                                              : LucideIcons.folder),
                                      size: 14,
                                      color: isSelected ? colors.primary : colors.textMuted,
                                    ),
                                    const SizedBox(width: 8),
                                    Expanded(
                                      child: Text(
                                        node['name'] as String? ?? '',
                                        overflow: TextOverflow.ellipsis,
                                        style: ForensicTheme.uiText(
                                          colors,
                                          fontSize: 12.5,
                                          fontWeight: isSelected ? FontWeight.w600 : FontWeight.w400,
                                        ),
                                      ),
                                    ),
                                    Text(
                                      AegisFormatters.formatCount(count),
                                      style: ForensicTheme.monoText(
                                        colors,
                                        fontSize: 11.5,
                                        color: colors.textMuted,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
                ),
              ],
            ),
          ),
        ),

        // 2. Center Artifact Table / Gallery
        Expanded(
          flex: 3,
          child: Column(
            children: [
              // Filter & View Switch Bar
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                decoration: BoxDecoration(
                  color: colors.panel,
                  border: Border(bottom: BorderSide(color: colors.border)),
                ),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    _FilterChipBtn(
                      label: 'Deleted',
                      active: _stateFilter == 'deleted',
                      colors: colors,
                      onTap: () => _toggleStateFilter('deleted'),
                    ),
                    _FilterChipBtn(
                      label: 'Likely recoverable',
                      active: _recFilter == 'intact',
                      colors: colors,
                      onTap: () => _toggleRecFilter('intact'),
                    ),
                    SizedBox(
                      width: 200,
                      height: 30,
                      child: TextField(
                        controller: _searchCtrl,
                        style: ForensicTheme.uiText(colors, fontSize: 12.5),
                        decoration: const InputDecoration(
                          hintText: 'Filter filename or SHA-256',
                          prefixIcon: Icon(LucideIcons.search, size: 14),
                          contentPadding: EdgeInsets.symmetric(horizontal: 8, vertical: 0),
                        ),
                        onSubmitted: (_) => _refreshQuery(),
                      ),
                    ),
                    if (ws.selectedArtifactIds.isNotEmpty) ...[
                      OutlinedButton.icon(
                        onPressed: isAuditor
                            ? null
                            : () => ref.read(proWorkspaceProvider.notifier).bulkAction(
                                  ws.activeCaseId!,
                                  action: 'restore',
                                ),
                        icon: const Icon(LucideIcons.download, size: 13),
                        label: Text('Restore (${ws.selectedArtifactIds.length})'),
                      ),
                      OutlinedButton.icon(
                        onPressed: () => ref.read(proWorkspaceProvider.notifier).bulkAction(
                              ws.activeCaseId!,
                              action: 'export_hashes',
                            ),
                        icon: const Icon(LucideIcons.hash, size: 13),
                        label: const Text('Export hashes'),
                      ),
                    ],
                    const SizedBox(width: 8),
                    SegmentedButton<_EvidenceSubView>(
                      segments: const [
                        ButtonSegment(value: _EvidenceSubView.table, label: Text('Table')),
                        ButtonSegment(value: _EvidenceSubView.gallery, label: Text('Gallery')),
                        ButtonSegment(value: _EvidenceSubView.timeline, label: Text('Timeline')),
                      ],
                      selected: {_subView},
                      onSelectionChanged: (s) {
                        if (s.first == _EvidenceSubView.timeline) {
                          ref.read(proTabProvider.notifier).state = ProTab.timeline;
                        } else {
                          setState(() => _subView = s.first);
                        }
                      },
                    ),
                  ],
                ),
              ),

              // Sticky Column Headers (Table Mode)
              if (_subView == _EvidenceSubView.table)
                Container(
                  color: colors.panel,
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  child: Row(
                    children: [
                      const SizedBox(width: 28),
                      Expanded(flex: 3, child: Text('Name', style: _hdrStyle(colors))),
                      Expanded(flex: 1, child: Text('State', style: _hdrStyle(colors))),
                      Expanded(flex: 2, child: Text('Recoverability', style: _hdrStyle(colors))),
                      Expanded(flex: 1, child: Text('Size', style: _hdrStyle(colors))),
                      Expanded(flex: 2, child: Text('Modified', style: _hdrStyle(colors))),
                      Expanded(flex: 2, child: Text('Original path', style: _hdrStyle(colors))),
                    ],
                  ),
                ),
              Divider(height: 1, color: colors.border),

              // Main Content
              Expanded(
                child: ws.isLoading && ws.artifacts.isEmpty
                    ? const Center(child: CircularProgressIndicator())
                    : ws.artifacts.isEmpty
                        ? const AegisEmptyState(
                            icon: LucideIcons.fileSearch,
                            title: 'No matching artifacts',
                            message: 'Adjust filters or run a scan on the attached evidence source.',
                          )
                        : _subView == _EvidenceSubView.table
                            ? ListView.builder(
                                itemCount: ws.artifacts.length,
                                itemBuilder: (context, idx) {
                                  final art = ws.artifacts[idx];
                                  final id = art['id'] as String? ?? '';
                                  final isChecked = ws.selectedArtifactIds.contains(id);
                                  final isFocused = ws.focusedArtifactId == id;
                                  return InkWell(
                                    onTap: () {
                                      ref.read(proWorkspaceProvider.notifier).toggleArtifactSelection(
                                            id,
                                            multi: HardwareKeyboard.instance.isControlPressed ||
                                                HardwareKeyboard.instance.isShiftPressed,
                                          );
                                      ref.read(proWorkspaceProvider.notifier).inspectArtifact(
                                            ws.activeCaseId!,
                                            id,
                                          );
                                    },
                                    child: Container(
                                      color: isFocused || isChecked
                                          ? colors.selectedRow
                                          : (idx.isOdd ? colors.panel.withValues(alpha: 0.4) : Colors.transparent),
                                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                                      child: Row(
                                        children: [
                                          SizedBox(
                                            width: 28,
                                            child: Checkbox(
                                              value: isChecked,
                                              onChanged: (_) => ref
                                                  .read(proWorkspaceProvider.notifier)
                                                  .toggleArtifactSelection(id),
                                            ),
                                          ),
                                          Expanded(
                                            flex: 3,
                                            child: Row(
                                              children: [
                                                Expanded(
                                                  child: Text(
                                                    art['name'] as String? ?? '',
                                                    overflow: TextOverflow.ellipsis,
                                                    style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w500),
                                                  ),
                                                ),
                                                if (art['experimental'] == true)
                                                  Flexible(
                                                    child: Padding(
                                                      padding: const EdgeInsets.only(left: 4),
                                                      child: StatusBadge(
                                                        label: 'Experimental',
                                                        color: colors.warning,
                                                      ),
                                                    ),
                                                  ),
                                              ],
                                            ),
                                          ),
                                          Expanded(
                                            flex: 1,
                                            child: Text(
                                              art['state'] as String? ?? '',
                                              style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                                            ),
                                          ),
                                          Expanded(
                                            flex: 2,
                                            child: Align(
                                              alignment: Alignment.centerLeft,
                                              child: RecoverabilityBadge(
                                                recoverability: art['recoverability'] as String? ?? 'partial',
                                                tokens: colors,
                                              ),
                                            ),
                                          ),
                                          Expanded(
                                            flex: 1,
                                            child: Text(
                                              AegisFormatters.formatBytes(
                                                  (art['size_bytes'] as num?)?.toInt() ?? 0),
                                              style: ForensicTheme.monoText(colors, fontSize: 12),
                                            ),
                                          ),
                                          Expanded(
                                            flex: 2,
                                            child: Text(
                                              (art['modified_at'] as String? ?? 'unknown').split('T').first,
                                              overflow: TextOverflow.ellipsis,
                                              style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                                            ),
                                          ),
                                          Expanded(
                                            flex: 2,
                                            child: Text(
                                              art['original_path'] as String? ?? '',
                                              overflow: TextOverflow.ellipsis,
                                              style: ForensicTheme.monoText(colors, color: colors.textMuted, fontSize: 11.5),
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  );
                                },
                              )
                            : GridView.builder(
                                padding: const EdgeInsets.all(12),
                                gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
                                  maxCrossAxisExtent: 200,
                                  mainAxisSpacing: 10,
                                  crossAxisSpacing: 10,
                                  childAspectRatio: 1.15,
                                ),
                                itemCount: ws.artifacts.length,
                                itemBuilder: (context, idx) {
                                  final art = ws.artifacts[idx];
                                  final id = art['id'] as String? ?? '';
                                  return InkWell(
                                    onTap: () => ref
                                        .read(proWorkspaceProvider.notifier)
                                        .inspectArtifact(ws.activeCaseId!, id),
                                    child: Container(
                                      padding: const EdgeInsets.all(10),
                                      decoration: BoxDecoration(
                                        color: colors.panel,
                                        border: Border.all(
                                          color: ws.focusedArtifactId == id ? colors.primary : colors.border,
                                        ),
                                        borderRadius: BorderRadius.circular(6),
                                      ),
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Icon(LucideIcons.file, size: 24, color: colors.primary),
                                          const Spacer(),
                                          Text(
                                            art['name'] as String? ?? '',
                                            maxLines: 1,
                                            overflow: TextOverflow.ellipsis,
                                            style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600),
                                          ),
                                          const SizedBox(height: 4),
                                          RecoverabilityBadge(
                                            recoverability: art['recoverability'] as String? ?? 'partial',
                                            tokens: colors,
                                          ),
                                        ],
                                      ),
                                    ),
                                  );
                                },
                              ),
              ),
            ],
          ),
        ),

        // 3. Right Inspector Panel
        SizedBox(
          width: 390,
          child: Container(
            decoration: BoxDecoration(
              color: colors.panel,
              border: Border(left: BorderSide(color: colors.border)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Inspector Tab Strip
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                  decoration: BoxDecoration(
                    border: Border(bottom: BorderSide(color: colors.border)),
                  ),
                  child: SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: [
                        _InspectorTabBtn('Preview', _inspectorTab == _InspectorTab.preview, colors,
                            () => setState(() => _inspectorTab = _InspectorTab.preview)),
                        _InspectorTabBtn('Hex', _inspectorTab == _InspectorTab.hex, colors,
                            () => setState(() => _inspectorTab = _InspectorTab.hex)),
                        _InspectorTabBtn('Metadata', _inspectorTab == _InspectorTab.metadata, colors,
                            () => setState(() => _inspectorTab = _InspectorTab.metadata)),
                        _InspectorTabBtn('Strings', _inspectorTab == _InspectorTab.strings, colors,
                            () {
                          setState(() => _inspectorTab = _InspectorTab.strings);
                          if (ws.primaryMediaId != null) {
                            ref.read(proWorkspaceProvider.notifier).loadStrings(
                                  ws.activeCaseId!,
                                  ws.primaryMediaId!,
                                );
                          }
                        }),
                        _InspectorTabBtn('Provenance', _inspectorTab == _InspectorTab.provenance, colors,
                            () => setState(() => _inspectorTab = _InspectorTab.provenance)),
                      ],
                    ),
                  ),
                ),
                Expanded(child: _buildInspectorBody(ws, colors)),
              ],
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildInspectorBody(ProWorkspaceState ws, AegisColorTokens colors) {
    final insp = ws.inspectorData;
    final art = insp?['artifact'] as Map<String, dynamic>?;

    if (_inspectorTab == _InspectorTab.hex) {
      final hexStr = ws.hexData?['hex'] as String? ?? '';
      final offset = (ws.hexData?['offset'] as num?)?.toInt() ?? 0;
      final entropy = ws.hexData?['entropy'] as num? ?? 0;
      final annotations = (ws.hexData?['annotations'] as List<dynamic>? ?? []);

      return Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (art != null) ...[
              Text(art['name'] as String? ?? '',
                  style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14)),
              const SizedBox(height: 6),
            ],
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _offsetCtrl,
                    style: ForensicTheme.monoText(colors, fontSize: 12),
                    decoration: const InputDecoration(
                      labelText: 'Offset (bytes)',
                      isDense: true,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                OutlinedButton(
                  onPressed: ws.primaryMediaId == null
                      ? null
                      : () {
                          final off = int.tryParse(_offsetCtrl.text.trim()) ?? 0;
                          ref.read(proWorkspaceProvider.notifier).readHex(
                                ws.activeCaseId!,
                                ws.primaryMediaId!,
                                offset: off,
                                length: 512,
                              );
                        },
                  child: const Text('Go'),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _hexSearchCtrl,
                    style: ForensicTheme.monoText(colors, fontSize: 12),
                    decoration: const InputDecoration(
                      labelText: 'Search ASCII',
                      isDense: true,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                OutlinedButton(
                  onPressed: ws.primaryMediaId == null
                      ? null
                      : () {
                          if (_hexSearchCtrl.text.isEmpty) return;
                          ref.read(proWorkspaceProvider.notifier).searchHex(
                                ws.activeCaseId!,
                                ws.primaryMediaId!,
                                query: _hexSearchCtrl.text,
                              );
                        },
                  child: const Text('Find'),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              'Offset: ${AegisFormatters.formatHexOffset(offset)} · Entropy: ${entropy.toStringAsFixed(2)} bits/byte',
              style: ForensicTheme.monoText(colors, fontSize: 11.5, color: colors.textMuted),
            ),
            if (annotations.isNotEmpty) ...[
              const SizedBox(height: 6),
              Wrap(
                spacing: 6,
                children: annotations
                    .map((a) => StatusBadge(
                          label: (a as Map<String, dynamic>)['label'] as String? ?? '',
                          color: colors.success,
                          
                        ))
                    .toList(),
              ),
            ],
            const SizedBox(height: 8),
            Expanded(
              child: Container(
                width: double.infinity,
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: colors.background,
                  border: Border.all(color: colors.border),
                  borderRadius: BorderRadius.circular(4),
                ),
                child: hexStr.isEmpty
                    ? Center(
                        child: Text(
                          'Select a file or enter an offset to inspect raw sectors.',
                          style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12),
                        ),
                      )
                    : SingleChildScrollView(
                        child: SelectableText(
                          _formatHexLines(hexStr, offset),
                          style: ForensicTheme.monoText(colors, fontSize: 11.5),
                        ),
                      ),
              ),
            ),
          ],
        ),
      );
    }

    if (art == null) {
      return const AegisEmptyState(
        icon: LucideIcons.mousePointerClick,
        title: 'Select an artifact',
        message: 'Click any row in the evidence table to inspect its metadata, headers, and provenance.',
      );
    }

    if (_inspectorTab == _InspectorTab.metadata) {
      final macb = insp?['metadata'] as Map<String, dynamic>? ?? {};
      return ListView(
        padding: const EdgeInsets.all(12),
        children: [
          Text('MACB Timestamps (\$SI)',
              style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          _kvRow('Created', '${macb['created_si'] ?? 'unknown'}', colors),
          _kvRow('Modified', '${macb['modified_si'] ?? 'unknown'}', colors),
          _kvRow('Accessed', '${macb['accessed_si'] ?? 'unknown'}', colors),
          _kvRow('SHA-256', '${art['sha256'] ?? 'Not yet computed'}', colors),
        ],
      );
    }

    if (_inspectorTab == _InspectorTab.provenance) {
      final prov = insp?['provenance'] as Map<String, dynamic>? ?? {};
      final runs = (prov['data_runs'] as List<dynamic>? ?? []);
      final hint = insp?['classifier_hint'] as Map<String, dynamic>?;
      return ListView(
        padding: const EdgeInsets.all(12),
        children: [
          _kvRow('Source offset', AegisFormatters.formatHexOffset((prov['source_offset'] as num?)?.toInt() ?? 0), colors),
          _kvRow('Overwritten', '${prov['overwritten_percent'] ?? 0}%', colors),
          if (prov['is_experimental'] == true)
            _kvRow('Fragmentation', 'Experimental (carved)', colors),
          if (hint != null && hint['is_reliable'] == true)
            _kvRow('Possible type (hint)', '${hint['predicted_type']}', colors),
          const SizedBox(height: 10),
          Text('Data runs (${runs.length})',
              style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600)),
          const SizedBox(height: 6),
          for (final r in runs)
            Text(
              'offset ${(r as Map)['offset']} · length ${r['length']} B',
              style: ForensicTheme.monoText(colors, fontSize: 11.5, color: colors.textMuted),
            ),
        ],
      );
    }

    if (_inspectorTab == _InspectorTab.strings) {
      return ListView.builder(
        padding: const EdgeInsets.all(12),
        itemCount: ws.stringsList.length,
        itemBuilder: (context, idx) {
          final s = ws.stringsList[idx];
          return Padding(
            padding: const EdgeInsets.symmetric(vertical: 2),
            child: Text(
              '${AegisFormatters.formatHexOffset((s['offset'] as num?)?.toInt() ?? 0)}  ${s['value']}',
              style: ForensicTheme.monoText(colors, fontSize: 11.5),
            ),
          );
        },
      );
    }

    return Padding(
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(art['name'] as String? ?? '',
              style: ForensicTheme.uiText(colors, fontWeight: FontWeight.w600, fontSize: 14)),
          const SizedBox(height: 8),
          RecoverabilityBadge(
            recoverability: art['recoverability'] as String? ?? 'partial',
            tokens: colors,
          ),
          const SizedBox(height: 12),
          Text(
            'Size: ${AegisFormatters.formatBytes((art['size_bytes'] as num?)?.toInt() ?? 0)}',
            style: ForensicTheme.uiText(colors, color: colors.textMuted),
          ),
        ],
      ),
    );
  }

  Widget _kvRow(String k, String v, AegisColorTokens colors) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 110,
            child: Text(k, style: ForensicTheme.uiText(colors, color: colors.textMuted, fontSize: 12)),
          ),
          Expanded(
            child: SelectableText(v, style: ForensicTheme.monoText(colors, fontSize: 12)),
          ),
        ],
      ),
    );
  }

  String _formatHexLines(String hex, int baseOffset) {
    final buf = StringBuffer();
    for (int i = 0; i < hex.length; i += 32) {
      final chunk = hex.substring(i, (i + 32).clamp(0, hex.length));
      final addr = (baseOffset + (i ~/ 2)).toRadixString(16).padLeft(8, '0').toUpperCase();
      final bytes = <String>[];
      final ascii = StringBuffer();
      for (int j = 0; j < chunk.length; j += 2) {
        final pair = chunk.substring(j, j + 2);
        bytes.add(pair.toUpperCase());
        final code = int.tryParse(pair, radix: 16) ?? 0;
        ascii.write(code >= 32 && code <= 126 ? String.fromCharCode(code) : '.');
      }
      buf.writeln('$addr  ${bytes.join(' ').padRight(47)}  $ascii');
    }
    return buf.toString();
  }

  TextStyle _hdrStyle(AegisColorTokens colors) =>
      ForensicTheme.uiText(colors, fontSize: 11.5, fontWeight: FontWeight.w600, color: colors.textMuted);

  void _toggleStateFilter(String value) {
    setState(() => _stateFilter = _stateFilter == value ? null : value);
    _refreshQuery();
  }

  void _toggleRecFilter(String value) {
    setState(() => _recFilter = _recFilter == value ? null : value);
    _refreshQuery();
  }

  void _refreshQuery() {
    final cid = ref.read(proWorkspaceProvider).activeCaseId;
    if (cid == null) return;
    ref.read(proWorkspaceProvider.notifier).queryArtifacts(
          cid,
          stateFilter: _stateFilter,
          recoverability: _recFilter,
          search: _searchCtrl.text.trim(),
        );
  }
}

class _FilterChipBtn extends StatelessWidget {
  final String label;
  final bool active;
  final AegisColorTokens colors;
  final VoidCallback onTap;

  const _FilterChipBtn({
    required this.label,
    required this.active,
    required this.colors,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(4),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        decoration: BoxDecoration(
          color: active ? colors.selectedRow : colors.background,
          border: Border.all(color: active ? colors.primary : colors.border),
          borderRadius: BorderRadius.circular(4),
        ),
        child: Text(
          label,
          style: ForensicTheme.uiText(
            colors,
            fontSize: 12,
            color: active ? colors.textPrimary : colors.textMuted,
          ),
        ),
      ),
    );
  }
}

class _InspectorTabBtn extends StatelessWidget {
  final String label;
  final bool active;
  final AegisColorTokens colors;
  final VoidCallback onTap;

  const _InspectorTabBtn(this.label, this.active, this.colors, this.onTap);

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
        decoration: BoxDecoration(
          border: Border(
            bottom: BorderSide(
              color: active ? colors.primary : Colors.transparent,
              width: 2,
            ),
          ),
        ),
        child: Text(
          label,
          style: ForensicTheme.uiText(
            colors,
            fontSize: 12,
            fontWeight: active ? FontWeight.w600 : FontWeight.w400,
            color: active ? colors.textPrimary : colors.textMuted,
          ),
        ),
      ),
    );
  }
}

