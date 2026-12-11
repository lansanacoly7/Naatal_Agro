import 'dart:async';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../features/ai/data/ai_provider.dart';
import '../../features/ai/data/services/voice_service.dart';
import '../../ui/ui.dart';

/// Panneau vocal de Naatal IA, pensé pour quelqu'un qui ne lit pas : on appuie sur le micro, on parle, et quand on se
/// tait le message part tout seul. Rien à lire, rien à relire ; une action (dépense, vente…) reste confirmée ensuite
/// par OUI ou NON dans la discussion.
///
/// Le son est gardé sur le téléphone puis envoyé EN UNE FOIS : une coupure réseau ne fait rien perdre, il suffit de
/// renvoyer sans reparler.
class VoiceSheet extends ConsumerStatefulWidget {
  const VoiceSheet({super.key, required this.onSend});

  /// Reçoit ce que la personne a dit.
  final ValueChanged<String> onSend;

  @override
  ConsumerState<VoiceSheet> createState() => _VoiceSheetState();
}

enum _Phase { starting, listening, sending, error }

class _VoiceSheetState extends ConsumerState<VoiceSheet> {
  static const _bytesPerSecond = 32000; // 16 kHz, 16 bits, mono
  static const _silenceToStop = _bytesPerSecond * 2; // 2 secondes de silence après avoir parlé
  static const _maxBytes = _bytesPerSecond * 30;
  static const _minBytes = _bytesPerSecond ~/ 2;
  static const _speechFloor = 600.0; // en dessous, ce n'est que le bruit de fond

  final BytesBuilder _sound = BytesBuilder();
  StreamSubscription<Uint8List>? _sub;
  Timer? _deaf;
  _Phase _phase = _Phase.starting;
  Uint8List? _recorded; // gardé pour pouvoir renvoyer sans reparler
  String? _error;
  double _level = 0;
  double _noise = double.infinity;
  bool _spoke = false;
  int _silence = 0;

  // Gardés dès l'ouverture : `ref` ne doit plus être lu une fois le panneau fermé
  late final VoiceService _voice = ref.read(voiceServiceProvider);
  late final AiRepository _repo = ref.read(aiRepositoryProvider);

  @override
  void initState() {
    super.initState();
    _start();
  }

  @override
  void dispose() {
    _deaf?.cancel();
    _sub?.cancel();
    _voice.stopLive();
    super.dispose();
  }

  Future<void> _start() async {
    _sound.clear();
    _recorded = null;
    _error = null;
    _level = 0;
    _noise = double.infinity;
    _spoke = false;
    _silence = 0;
    setState(() => _phase = _Phase.starting);
    await _voice.stopSpeaking(); // le micro ne doit pas entendre la réponse précédente
    final stream = await _voice.startLive();
    if (!mounted) return;
    if (stream == null) {
      _fail('Le micro est bloqué. Autorisez le micro, puis réessayez.');
      return;
    }
    _sub = stream.listen(_hear);
    // Certains téléphones ouvrent le micro sans jamais envoyer de son : on le dit au lieu d'attendre sans fin
    _deaf = Timer(const Duration(seconds: 6), () {
      if (mounted && _phase == _Phase.listening && _sound.isEmpty) {
        _stopMic();
        _fail('Le micro ne marche pas. Réessayez.');
      }
    });
    HapticFeedback.mediumImpact();
    setState(() => _phase = _Phase.listening);
  }

  /// Reçoit un morceau de son : mesure le volume et s'arrête tout seul quand la personne se tait.
  void _hear(Uint8List chunk) {
    if (_phase != _Phase.listening || chunk.length < 2) return;
    _sound.add(chunk);
    final volume = _volume(chunk);
    _noise = math.min(_noise, math.max(volume, 50));
    final speaking = volume > math.max(_speechFloor, math.min(_noise * 3, 3000));
    if (speaking) {
      _spoke = true;
      _silence = 0;
    } else if (_spoke) {
      _silence += chunk.length;
    }
    setState(() => _level = (volume / 5000).clamp(0.0, 1.0));
    if ((_spoke && _silence >= _silenceToStop) || _sound.length >= _maxBytes) _finish();
  }

  /// Volume moyen (valeur efficace) d'un morceau de son PCM 16 bits.
  static double _volume(Uint8List chunk) {
    final data = ByteData.sublistView(chunk);
    final samples = chunk.length ~/ 2;
    var sum = 0.0;
    for (var i = 0; i < samples; i++) {
      final s = data.getInt16(i * 2, Endian.little).toDouble();
      sum += s * s;
    }
    return math.sqrt(sum / samples);
  }

  void _stopMic() {
    _deaf?.cancel();
    unawaited(_sub?.cancel());
    unawaited(_voice.stopLive());
  }

  Future<void> _finish() async {
    if (_phase != _Phase.listening) return;
    _stopMic();
    HapticFeedback.mediumImpact();
    final pcm = _sound.takeBytes();
    if (pcm.length < _minBytes) {
      _fail('Je n\'ai rien entendu. Parlez plus près du téléphone.');
      return;
    }
    _recorded = wavFromPcm(pcm);
    await _send();
  }

  Future<void> _send() async {
    final audio = _recorded;
    if (audio == null) return;
    setState(() => _phase = _Phase.sending);
    final language = ref.read(aiLanguageProvider).toLowerCase().startsWith('wo') ? 'wo' : 'fr';
    try {
      final text = (await _repo.transcribeAudio(audio, language: language)).trim();
      if (!mounted) return;
      if (text.isEmpty) throw const VoiceException('Je n\'ai rien entendu. Parlez plus près du téléphone.');
      Navigator.pop(context);
      widget.onSend(text);
    } catch (e) {
      if (!mounted) return;
      _fail(e is VoiceException ? e.message : 'Le message n\'est pas parti. Réessayez.');
    }
  }

  void _fail(String message) => setState(() {
        _phase = _Phase.error;
        _error = message;
      });

  void _cancel() {
    _stopMic();
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final c = context.c;
    final listening = _phase == _Phase.listening;
    final failed = _phase == _Phase.error;
    return Padding(
      padding: const EdgeInsets.fromLTRB(Space.xxl, Space.s, Space.xxl, Space.xl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Align(
            alignment: Alignment.centerRight,
            child: IconButton(tooltip: 'Fermer', iconSize: 30, icon: const Icon(Icons.close_rounded), onPressed: _cancel),
          ),
          // Le rond grossit avec la voix : la personne VOIT que le téléphone l'entend
          SizedBox(
            height: 180,
            child: Center(
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 120),
                width: listening ? 130 + _level * 50 : 130,
                height: listening ? 130 + _level * 50 : 130,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: failed ? c.clay.withValues(alpha: 0.15) : (listening ? c.accent : c.surfaceAlt),
                ),
                child: switch (_phase) {
                  _Phase.starting || _Phase.sending => Center(child: CircularProgressIndicator(color: c.accent, strokeWidth: 5)),
                  _Phase.listening => Icon(Icons.mic_rounded, size: 72, color: c.onAccent),
                  _Phase.error => Icon(Icons.mic_off_rounded, size: 64, color: c.clay),
                },
              ),
            ),
          ),
          const SizedBox(height: Space.l),
          Text(
            switch (_phase) {
              _Phase.starting => 'Un instant…',
              _Phase.listening => 'Parlez maintenant',
              _Phase.sending => 'J\'ai entendu…',
              _Phase.error => _error ?? 'Réessayez.',
            },
            textAlign: TextAlign.center,
            style: T.title(color: failed ? c.clay : c.ink).copyWith(fontSize: failed ? 20 : 26),
          ),
          const SizedBox(height: Space.xl),
          if (failed) ...[
            if (_recorded != null) ...[
              PillButton(label: 'Renvoyer', icon: Icons.send_rounded, expand: true, onPressed: _send),
              const SizedBox(height: Space.s),
            ],
            PillButton(
              label: 'Parler à nouveau',
              icon: Icons.mic_rounded,
              variant: _recorded != null ? PillVariant.secondary : PillVariant.primary,
              expand: true,
              onPressed: _start,
            ),
          ] else
            PillButton(
              label: 'J\'ai fini',
              icon: Icons.check_rounded,
              expand: true,
              loading: !listening,
              onPressed: listening ? _finish : null,
            ),
        ],
      ),
    );
  }
}

/// Ajoute l'en-tête WAV au son brut (PCM 16 bits, 16 kHz, mono) pour que le service de transcription le lise.
Uint8List wavFromPcm(Uint8List pcm, {int sampleRate = 16000}) {
  final header = ByteData(44);
  void text(int at, String value) {
    for (var i = 0; i < value.length; i++) {
      header.setUint8(at + i, value.codeUnitAt(i));
    }
  }

  text(0, 'RIFF');
  header.setUint32(4, 36 + pcm.length, Endian.little);
  text(8, 'WAVE');
  text(12, 'fmt ');
  header.setUint32(16, 16, Endian.little);
  header.setUint16(20, 1, Endian.little);
  header.setUint16(22, 1, Endian.little);
  header.setUint32(24, sampleRate, Endian.little);
  header.setUint32(28, sampleRate * 2, Endian.little);
  header.setUint16(32, 2, Endian.little);
  header.setUint16(34, 16, Endian.little);
  text(36, 'data');
  header.setUint32(40, pcm.length, Endian.little);
  return (BytesBuilder()
        ..add(header.buffer.asUint8List())
        ..add(pcm))
      .takeBytes();
}
