import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:nataal_agro/features/ai/data/ai_provider.dart';
import 'package:nataal_agro/features/ai/data/services/voice_service.dart';
import 'package:nataal_agro/screens/assistant/voice_sheet.dart';
import 'package:nataal_agro/ui/ui.dart';

class FakeVoice implements VoiceService {
  FakeVoice(this.stream, {this.available = true});

  final StreamController<Uint8List> stream;
  final bool available;

  @override
  Future<Stream<Uint8List>?> startLive() async => available ? stream.stream : null;

  @override
  Future<void> stopLive() async {}

  @override
  Future<void> stopSpeaking() async {}

  @override
  dynamic noSuchMethod(Invocation invocation) => null;
}

class FakeRepository implements AiRepository {
  final List<Uint8List> uploads = [];
  String answer = 'J\'ai acheté de l\'engrais à 5000';
  int failures = 0;

  @override
  Future<String> transcribeAudio(Uint8List audioBytes, {String language = 'fr'}) async {
    uploads.add(audioBytes);
    if (failures > 0) {
      failures--;
      throw const VoiceException('Impossible de joindre le service de transcription.');
    }
    return answer;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => null;
}

/// Une seconde de son, forte (voix) ou muette (silence).
Uint8List second({required bool voice}) {
  final data = ByteData(32000);
  if (voice) {
    for (var i = 0; i < 16000; i++) {
      data.setInt16(i * 2, i.isEven ? 6000 : -6000, Endian.little);
    }
  }
  return data.buffer.asUint8List();
}

Future<void> openSheet(WidgetTester tester, FakeVoice voice, FakeRepository repo, ValueChanged<String> onSend) async {
  tester.view.physicalSize = const Size(390, 900) * 2;
  tester.view.devicePixelRatio = 2;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [voiceServiceProvider.overrideWithValue(voice), aiRepositoryProvider.overrideWithValue(repo)],
      child: MaterialApp(
        theme: NaatalTheme.light,
        home: Builder(
          builder: (context) => Scaffold(
            body: TextButton(
              onPressed: () => showModalBottomSheet<void>(context: context, isScrollControlled: true, builder: (_) => VoiceSheet(onSend: onSend)),
              child: const Text('ouvrir'),
            ),
          ),
        ),
      ),
    ),
  );
  await tester.tap(find.text('ouvrir'));
  await settle(tester);
}

Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 6; i++) {
    await tester.pump(const Duration(milliseconds: 150));
  }
}

void main() {
  testWidgets('on parle puis on se tait : le message part tout seul, en un seul envoi', (tester) async {
    final stream = StreamController<Uint8List>();
    final repo = FakeRepository();
    final sent = <String>[];
    await openSheet(tester, FakeVoice(stream), repo, sent.add);
    expect(find.text('Parlez maintenant'), findsOneWidget);

    stream.add(second(voice: true));
    stream.add(second(voice: true));
    await settle(tester);
    expect(repo.uploads, isEmpty, reason: 'rien ne part pendant qu\'on parle');

    stream.add(second(voice: false));
    stream.add(second(voice: false));
    await settle(tester);

    expect(repo.uploads, hasLength(1));
    expect(repo.uploads.single.length, 44 + 4 * 32000);
    expect(String.fromCharCodes(repo.uploads.single.sublist(0, 4)), 'RIFF');
    expect(sent, ['J\'ai acheté de l\'engrais à 5000']);
    expect(find.byType(VoiceSheet), findsNothing);
    unawaited(stream.close());
  });

  testWidgets('un silence avant de commencer à parler n\'arrête pas le micro', (tester) async {
    final stream = StreamController<Uint8List>();
    final repo = FakeRepository();
    await openSheet(tester, FakeVoice(stream), repo, (_) {});
    for (var i = 0; i < 4; i++) {
      stream.add(second(voice: false));
    }
    await settle(tester);
    expect(find.text('Parlez maintenant'), findsOneWidget);
    expect(repo.uploads, isEmpty);
    unawaited(stream.close());
  });

  testWidgets('réseau coupé : on renvoie le même son sans reparler', (tester) async {
    final stream = StreamController<Uint8List>();
    final repo = FakeRepository()..failures = 1;
    final sent = <String>[];
    await openSheet(tester, FakeVoice(stream), repo, sent.add);
    stream.add(second(voice: true));
    await settle(tester);
    await tester.tap(find.text('J\'ai fini'));
    await settle(tester);
    expect(find.text('Renvoyer'), findsOneWidget);

    await tester.tap(find.text('Renvoyer'));
    await settle(tester);
    expect(repo.uploads, hasLength(2));
    expect(repo.uploads[1], repo.uploads[0]);
    expect(sent, hasLength(1));
    unawaited(stream.close());
  });

  testWidgets('un micro bloqué est dit clairement', (tester) async {
    final stream = StreamController<Uint8List>();
    await openSheet(tester, FakeVoice(stream, available: false), FakeRepository(), (_) {});
    expect(find.textContaining('Le micro est bloqué'), findsOneWidget);
    expect(find.text('Parler à nouveau'), findsOneWidget);
    unawaited(stream.close());
  });
}
