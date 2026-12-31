import 'package:flutter/material.dart';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lucide_icons/lucide_icons.dart';
import 'package:file_picker/file_picker.dart';
import '../providers/forensic_providers.dart';
import '../models/forensic_models.dart';
import '../widgets/artifact_card.dart';

class ArtifactsView extends ConsumerStatefulWidget {
  const ArtifactsView({super.key});

  @override
  ConsumerState<ArtifactsView> createState() => _ArtifactsViewState();
}

class _ArtifactsViewState extends ConsumerState<ArtifactsView> {
  String _filterText = '';
  bool _isExporting = false;

  @override
  Widget build(BuildContext context) {
    // Consume the global artifactsProvider (polls every 5 s via StreamProvider)
    final artifactsAsync = ref.watch(artifactsProvider);

    return artifactsAsync.when(
      data: (allArtifacts) => Padding(
        padding: const EdgeInsets.all(32.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildSearchHeader(allArtifacts),
            Expanded(child: _buildArtifactGrid(allArtifacts)),
          ],
        ),
      ),
      loading: () => const Center(
        child: CircularProgressIndicator(color: ForensicTheme.primary),
      ),
      error: (err, _) => Center(
        child: Text(
          'ERROR LOADING REPOSITORY: $err',
          style: const TextStyle(color: ForensicTheme.accent),
        ),
      ),
    );
  }

  // ── Search / filter header row ──────────────────────────────────────────────

  Widget _buildSearchHeader(List<ForensicArtifact> artifacts) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 32),
      child: Row(
        children: [
          // Icon badge
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: ForensicTheme.primary.withValues(alpha: 0.12),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: ForensicTheme.primary.withValues(alpha: 0.3)),
            ),
            child: const Icon(LucideIcons.fileSearch, color: ForensicTheme.primary, size: 24),
          ),
          const SizedBox(width: 16),
          Text(
            'ARTIFACT\nREPOSITORY',
            style: GoogleFonts.orbitron(
              textStyle: const TextStyle(
                color: Colors.white,
                fontSize: 18,
                fontWeight: FontWeight.bold,
                fontStyle: FontStyle.italic,
                letterSpacing: 2.0,
                height: 1.1,
              ),
            ),
          ),
          const SizedBox(width: 16),

          // Search bar — Expanded so it fills remaining space
          Expanded(
            child: Container(
              height: 48,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              decoration: BoxDecoration(
                color: const Color(0xFF141414),
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: ForensicTheme.border, width: 1.5),
              ),
              child: Row(
                children: [
                  const Icon(LucideIcons.search,
                      color: ForensicTheme.textSecondary, size: 18),
                  const SizedBox(width: 12),
                  Expanded(
                    child: TextField(
                      style:
                          GoogleFonts.jetBrainsMono(fontSize: 12, color: Colors.white),
                      decoration: InputDecoration(
                        hintText: 'FILTER BY HASH / FILENAME...',
                        hintStyle: GoogleFonts.jetBrainsMono(
                          color: ForensicTheme.textSecondary.withValues(alpha: 0.6),
                          fontSize: 11,
                          letterSpacing: 1.5,
                        ),
                        border: InputBorder.none,
                        isDense: true,
                      ),
                      onChanged: (val) => setState(() => _filterText = val),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 12),

          // Advanced filter button (icon + short label)
          OutlinedButton.icon(
            onPressed: () {},
            icon: const Icon(LucideIcons.filter, size: 14, color: Colors.white),
            label: Text(
              'FILTER',
              style: GoogleFonts.orbitron(
                  fontSize: 10,
                  fontWeight: FontWeight.bold,
                  color: Colors.white,
                  letterSpacing: 1.0),
            ),
            style: OutlinedButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
              side: BorderSide(color: ForensicTheme.border, width: 1.5),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
            ),
          ),
          const SizedBox(width: 12),

          // Export secured bundle button
          ElevatedButton.icon(
            onPressed: (artifacts.isEmpty || _isExporting)
                ? null
                : () => _exportSecuredBundle(artifacts),
            icon: _isExporting
                ? const SizedBox(
                    width: 14,
                    height: 14,
                    child: CircularProgressIndicator(
                        strokeWidth: 2, color: Colors.black))
                : const Icon(LucideIcons.download, size: 14, color: Colors.black),
            label: Text(
              _isExporting ? 'EXPORTING...' : 'EXPORT',
              style: GoogleFonts.orbitron(
                  fontSize: 10,
                  fontWeight: FontWeight.w900,
                  color: Colors.black,
                  letterSpacing: 1.0),
            ),
            style: ElevatedButton.styleFrom(
              backgroundColor: ForensicTheme.primary,
              foregroundColor: Colors.black,
              disabledBackgroundColor: ForensicTheme.primary.withValues(alpha: 0.3),
              elevation: 0,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
            ),
          ),
        ],
      ),
    );
  }

  // ── Artifact grid or empty state ────────────────────────────────────────────

  Widget _buildArtifactGrid(List<ForensicArtifact> allArtifacts) {
    // Apply filter
    final filtered = allArtifacts.where((a) {
      if (_filterText.isEmpty) return true;
      final q = _filterText.toLowerCase();
      return a.fileName.toLowerCase().contains(q) ||
          a.artifactId.toLowerCase().contains(q) ||
          a.fileType.toLowerCase().contains(q) ||
          a.sha256.toLowerCase().contains(q);
    }).toList();

    // Premium empty state — backend has no real artifacts yet
    if (allArtifacts.isEmpty) return _buildEmptyState();

    // Filter returned nothing
    if (filtered.isEmpty) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: ForensicTheme.surface,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: ForensicTheme.border),
              ),
              child: const Icon(LucideIcons.searchX,
                  color: ForensicTheme.textSecondary, size: 32),
            ),
            const SizedBox(height: 16),
            Text(
              'NO MATCHING ARTIFACTS',
              style: GoogleFonts.orbitron(
                  color: ForensicTheme.textSecondary,
                  fontSize: 13,
                  letterSpacing: 2),
            ),
            const SizedBox(height: 8),
            Text(
              'Adjust your filter or clear the search field',
              style: GoogleFonts.jetBrainsMono(
                  color: ForensicTheme.textSecondary.withValues(alpha: 0.5),
                  fontSize: 11),
            ),
          ],
        ),
      );
    }

    return GridView.builder(
      gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
        maxCrossAxisExtent: 280,
        mainAxisExtent: 310,
        crossAxisSpacing: 24,
        mainAxisSpacing: 24,
      ),
      itemCount: filtered.length,
      itemBuilder: (context, index) {
        final artifact = filtered[index];
        return InkWell(
          onTap: () => _showArtifactPreview(artifact),
          borderRadius: BorderRadius.circular(12),
          child: ArtifactCard(
            filename: artifact.originalFilename ?? artifact.fileName,
            id: artifact.artifactId,
            size: artifact.sizeHuman,
            entropy: artifact.mlConfidence,
            confidence: artifact.recoveryScore,
            status: _normaliseStatus(artifact.recoveryMethod),
            statusColor: ForensicTheme.primary,
            icon: _iconForArtifact(artifact),
            iconColor: _iconColorForArtifact(artifact),
            sha256: artifact.sha256,
            isVerified: artifact.isVerified,
            onDownload: () => _restoreArtifact(artifact),
            onMore: () => _showArtifactMenu(artifact),
          ),
        );
      },
    );
  }

  // ── Premium empty state ─────────────────────────────────────────────────────

  Widget _buildEmptyState() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          // Glowing icon container
          Container(
            width: 100,
            height: 100,
            decoration: BoxDecoration(
              color: ForensicTheme.primary.withValues(alpha: 0.06),
              borderRadius: BorderRadius.circular(20),
              border: Border.all(
                  color: ForensicTheme.primary.withValues(alpha: 0.2), width: 1.5),
              boxShadow: [
                BoxShadow(
                  color: ForensicTheme.primary.withValues(alpha: 0.08),
                  blurRadius: 40,
                  spreadRadius: 6,
                ),
              ],
            ),
            alignment: Alignment.center,
            child: Icon(
              LucideIcons.folderSearch,
              color: ForensicTheme.primary.withValues(alpha: 0.6),
              size: 44,
            ),
          ),
          const SizedBox(height: 28),

          Text(
            'ARTIFACT REPOSITORY CLEAR',
            style: GoogleFonts.orbitron(
              color: Colors.white,
              fontSize: 16,
              fontWeight: FontWeight.bold,
              letterSpacing: 3.0,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            'No recovered artifacts yet.\nInitialize a recovery scan to begin forensic evidence collection.',
            textAlign: TextAlign.center,
            style: GoogleFonts.jetBrainsMono(
              color: ForensicTheme.textSecondary.withValues(alpha: 0.7),
              fontSize: 12,
              height: 1.8,
              letterSpacing: 0.4,
            ),
          ),
          const SizedBox(height: 36),

          // Status pill
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
            decoration: BoxDecoration(
              color: ForensicTheme.surface,
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: ForensicTheme.border),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 8,
                  height: 8,
                  decoration: BoxDecoration(
                    color: ForensicTheme.primary.withValues(alpha: 0.7),
                    shape: BoxShape.circle,
                    boxShadow: [
                      BoxShadow(
                          color: ForensicTheme.primary.withValues(alpha: 0.5),
                          blurRadius: 6),
                    ],
                  ),
                ),
                const SizedBox(width: 12),
                Text(
                  'SYSTEM STATUS: AWAITING SCAN INPUT',
                  style: GoogleFonts.jetBrainsMono(
                    color: ForensicTheme.textSecondary,
                    fontSize: 10,
                    letterSpacing: 1.5,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  // ── Export / restore helpers ────────────────────────────────────────────────

  /// Bulk-export all currently visible (filtered) artifacts to a chosen folder.
  Future<void> _exportSecuredBundle(List<ForensicArtifact> artifacts) async {
    final String? destDir = await FilePicker.platform.getDirectoryPath(
      dialogTitle: 'SELECT SECURED BUNDLE EXPORT DESTINATION',
    );
    if (destDir == null || !mounted) return;

    setState(() => _isExporting = true);

    final api = ref.read(apiServiceProvider);
    int success = 0;
    int failed = 0;

    for (final artifact in artifacts) {
      try {
        final res = await api.restoreArtifact(artifact.artifactId, destDir);
        if (res != null) {
          success++;
        } else {
          failed++;
        }
      } catch (_) {
        failed++;
      }
    }

    if (!mounted) return;
    setState(() => _isExporting = false);

    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text(
        failed == 0
            ? '✓ SECURED BUNDLE EXPORTED: $success ARTIFACTS → $destDir'
            : '⚠ EXPORTED $success / ${artifacts.length} ARTIFACTS ($failed FAILED)',
        style: GoogleFonts.jetBrainsMono(fontSize: 11),
      ),
      backgroundColor: failed == 0 ? const Color(0xFF00C853) : Colors.orangeAccent,
      behavior: SnackBarBehavior.floating,
      duration: const Duration(seconds: 5),
    ));
  }

  /// Restore a single artifact — called from card download button.
  Future<void> _restoreArtifact(ForensicArtifact artifact) async {
    final String? destDir = await FilePicker.platform.getDirectoryPath(
      dialogTitle: 'RESTORATION DESTINATION FOR ${artifact.fileName.toUpperCase()}',
    );
    if (destDir == null || !mounted) return;

    final api = ref.read(apiServiceProvider);
    final res = await api.restoreArtifact(artifact.artifactId, destDir);

    if (!mounted) return;
    final ok = res != null && res['integrity_verified'] == true;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text(
        ok
            ? '✓ ${artifact.fileName} RESTORED AND VERIFIED'
            : '⚠ RESTORATION FAILED OR INTEGRITY MISMATCH',
        style: GoogleFonts.jetBrainsMono(fontSize: 11),
      ),
      backgroundColor: ok ? const Color(0xFF00C853) : ForensicTheme.accent,
      behavior: SnackBarBehavior.floating,
    ));
  }

  void _showArtifactMenu(ForensicArtifact artifact) {
    // Context menu placeholder — can be extended with verify / annotate actions
  }

  // ── Artifact preview dialog ─────────────────────────────────────────────────

  void _showArtifactPreview(ForensicArtifact artifact) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: const Color(0xFF0A0A0A),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(8),
          side: const BorderSide(color: ForensicTheme.border),
        ),
        titlePadding: EdgeInsets.zero,
        title: Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          decoration: const BoxDecoration(
            border: Border(bottom: BorderSide(color: ForensicTheme.border)),
          ),
          child: Row(
            children: [
              const Icon(LucideIcons.fileSearch, color: ForensicTheme.primary, size: 16),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  artifact.fileName.toUpperCase(),
                  style: GoogleFonts.jetBrainsMono(
                      color: Colors.white,
                      fontSize: 11,
                      fontWeight: FontWeight.w900,
                      letterSpacing: 1),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              IconButton(
                icon: const Icon(LucideIcons.x,
                    color: ForensicTheme.textSecondary, size: 16),
                onPressed: () => Navigator.pop(ctx),
              ),
            ],
          ),
        ),
        content: SizedBox(
          width: 800,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Metadata strip
              Container(
                padding: const EdgeInsets.all(12),
                margin: const EdgeInsets.only(bottom: 16),
                decoration: BoxDecoration(
                  color: ForensicTheme.surface,
                  borderRadius: BorderRadius.circular(4),
                  border: Border.all(color: ForensicTheme.border),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('SHA256: ${artifact.sha256}',
                        style: GoogleFonts.jetBrainsMono(
                            color: ForensicTheme.primary, fontSize: 10)),
                    const SizedBox(height: 4),
                    Text('PATH: ${(artifact.path == null || artifact.path!.isEmpty) ? "Secured Repository" : artifact.path!}',
                        style: GoogleFonts.jetBrainsMono(
                            color: ForensicTheme.textSecondary, fontSize: 10)),
                    const SizedBox(height: 4),
                    Text('LBA OFFSET: ${artifact.lba}',
                        style: GoogleFonts.jetBrainsMono(
                            color: ForensicTheme.textSecondary, fontSize: 10)),
                    const SizedBox(height: 4),
                    Text('RECOVERY SCORE: ${artifact.recoveryScore}%',
                        style: GoogleFonts.jetBrainsMono(
                            color: ForensicTheme.primary,
                            fontSize: 10,
                            fontWeight: FontWeight.bold)),
                  ],
                ),
              ),
              // Raw hex / content preview
              Flexible(
                child: FutureBuilder<Map<String, dynamic>?>(
                  future: ref
                      .read(apiServiceProvider)
                      .getArtifactPreview(artifact.sessionId, artifact.artifactId),
                  builder: (context, snapshot) {
                    if (snapshot.connectionState == ConnectionState.waiting) {
                      return const SizedBox(
                        height: 200,
                        child: Center(child: CircularProgressIndicator()),
                      );
                    }
                    final content = snapshot.data?['content'] ??
                        'HEX DUMP / RAW STREAM [SECURED INTEGRITY]';
                    return Container(
                      height: 350,
                      width: double.infinity,
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        color: Colors.black,
                        borderRadius: BorderRadius.circular(6),
                        border: Border.all(color: ForensicTheme.border),
                      ),
                      child: SingleChildScrollView(
                        child: Text(
                          content.toString(),
                          style: GoogleFonts.jetBrainsMono(
                            color: const Color(0xFF00FF00),
                            fontSize: 11,
                            height: 1.5,
                          ),
                        ),
                      ),
                    );
                  },
                ),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text(
              'CLOSE INSPECTOR',
              style: TextStyle(
                  color: ForensicTheme.textSecondary,
                  fontSize: 10,
                  fontWeight: FontWeight.bold),
            ),
          ),
        ],
      ),
    );
  }

  // ── Icon / colour helpers ───────────────────────────────────────────────────

  String _normaliseStatus(String method) {
    switch (method) {
      case 'MFT_RECONSTRUCTION':
        return 'REPAIRED';
      case 'SIGNATURE_CARVING':
        return 'RECOVERED';
      case 'FAT_RECONSTRUCTION':
        return 'RECOVERED';
      case 'MTP_ADB':
        return 'EXTRACTED';
      default:
        return method;
    }
  }

  IconData _iconForArtifact(ForensicArtifact a) {
    final n = a.fileName.toLowerCase();
    if (n.contains('sqlite') || n.contains('.db') || n.contains('metadata')) {
      return LucideIcons.database;
    } else if (n.contains('jpg') || n.contains('jpeg') || n.contains('png') ||
        n.contains('img') || n.contains('bmp') || n.contains('tiff')) {
      return LucideIcons.image;
    } else if (n.contains('pdf')) {
      return LucideIcons.fileText;
    } else if (n.contains('zip') || n.contains('rar') || n.contains('7z') ||
        n.contains('tar')) {
      return LucideIcons.archive;
    } else if (n.contains('mp4') || n.contains('mov') || n.contains('avi') ||
        n.contains('mkv')) {
      return LucideIcons.video;
    } else if (n.contains('mp3') || n.contains('wav') || n.contains('flac') ||
        n.contains('ogg')) {
      return LucideIcons.music;
    } else if (n.contains('json') || n.contains('.js') ||
        n.contains('script')) {
      return LucideIcons.fileCode;
    } else if (n.contains('bin') || n.contains('volume') ||
        n.contains('slice')) {
      return LucideIcons.package;
    }
    return LucideIcons.fileText;
  }

  Color _iconColorForArtifact(ForensicArtifact a) {
    final n = a.fileName.toLowerCase();
    if (n.contains('sqlite') || n.contains('.db') || n.contains('metadata')) {
      return ForensicTheme.primary;
    } else if (n.contains('jpg') || n.contains('jpeg') || n.contains('png') ||
        n.contains('img') || n.contains('bmp') || n.contains('tiff')) {
      return const Color(0xFF2979FF);
    } else if (n.contains('pdf')) {
      return Colors.redAccent;
    } else if (n.contains('zip') || n.contains('rar') || n.contains('7z') ||
        n.contains('tar')) {
      return Colors.purpleAccent;
    } else if (n.contains('mp4') || n.contains('mov') || n.contains('avi') ||
        n.contains('mkv')) {
      return Colors.blueAccent;
    } else if (n.contains('mp3') || n.contains('wav') || n.contains('flac') ||
        n.contains('ogg')) {
      return Colors.pinkAccent;
    } else if (n.contains('json') || n.contains('.js') ||
        n.contains('script')) {
      return Colors.greenAccent;
    } else if (n.contains('bin') || n.contains('volume') ||
        n.contains('slice')) {
      return Colors.orangeAccent;
    }
    return ForensicTheme.textSecondary;
  }
}
