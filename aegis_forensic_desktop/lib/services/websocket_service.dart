import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:web_socket_channel/web_socket_channel.dart';

/// Real-time WebSocket service for live scan telemetry
class WebSocketService {
  WebSocketChannel? _channel;
  final String _clientId;
  final StreamController<Map<String, dynamic>> _controller = StreamController<Map<String, dynamic>>.broadcast();
  Timer? _heartbeat;
  Timer? _reconnectTimer;
  bool _isConnected = false;
  int _reconnectAttempts = 0;

  WebSocketService({String? clientId})
      : _clientId = clientId ?? 'flutter_${DateTime.now().millisecondsSinceEpoch}';

  bool get isConnected => _isConnected;

  Future<void> _sendAuthHandshake() async {
    try {
      final home = Platform.environment['USERPROFILE'] ?? Platform.environment['HOME'];
      if (home != null) {
        final tokenFile = File('$home/.aegisrecover/auth_token');
        String? token;
        if (await tokenFile.exists()) {
          token = (await tokenFile.readAsString()).trim();
        } else {
          final fallback = File('$home/.aegis_token');
          if (await fallback.exists()) {
            token = (await fallback.readAsString()).trim();
          }
        }
        if (token != null && token.isNotEmpty) {
          _channel?.sink.add(jsonEncode({'type': 'auth', 'token': token}));
        }
      }
    } catch (_) {}
  }

  /// Connect to the backend WebSocket
  Stream<Map<String, dynamic>> connect() {
    if (_isConnected) return _controller.stream;

    try {
      final uri = Uri.parse('ws://127.0.0.1:8002/ws/$_clientId');
      _channel = WebSocketChannel.connect(uri);

      // Perform auth handshake before sending telemetry
      _sendAuthHandshake();

      _channel!.stream.listen(
        (data) {
          _reconnectAttempts = 0;
          _isConnected = true;
          try {
            final decoded = jsonDecode(data as String) as Map<String, dynamic>;
            _controller.add(decoded);
          } catch (e) {
            // Ignore malformed messages
          }
        },
        onError: (error) => _handleConnectionLoss(),
        onDone: () => _handleConnectionLoss(),
      );

      // Heartbeat every 15 seconds
      _heartbeat?.cancel();
      _heartbeat = Timer.periodic(const Duration(seconds: 15), (_) {
        if (_isConnected) {
          try {
            _channel?.sink.add(jsonEncode({'type': 'ping'}));
          } catch (e) {
            _handleConnectionLoss();
          }
        }
      });
    } catch (e) {
      _handleConnectionLoss();
    }

    return _controller.stream;
  }

  void _handleConnectionLoss() {
    _isConnected = false;
    _channel?.sink.close();
    _reconnect();
  }

  void _reconnect() {
    if (_reconnectTimer?.isActive ?? false) return;
    
    _reconnectAttempts++;
    final delay = Duration(seconds: (_reconnectAttempts < 6) ? (1 << _reconnectAttempts) : 32);
    
    _reconnectTimer = Timer(delay, () {
      connect();
    });
  }

  void disconnect() {
    _heartbeat?.cancel();
    _reconnectTimer?.cancel();
    _channel?.sink.close();
    _isConnected = false;
    _reconnectAttempts = 0;
  }

  void dispose() {
    disconnect();
    _controller.close();
  }
}
