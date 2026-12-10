import 'package:flutter/material.dart';

import '../../../ui/format.dart';
import '../data/models/crop_calendar.dart';

/// Photo d'une culture (images du catalogue des produits) ; `null` si on n'en a pas : l'écran montre alors une icône.
String? calendarCropImage(String key) {
  const files = {
    'mil': 'mil.webp',
    'sorgho': 'sorgho.webp',
    'mais': 'mais.webp',
    'riz': 'riz.webp',
    'fonio': 'fonio.webp',
    'manioc': 'manioc.webp',
    'pomme-de-terre': 'pomme_de_terre.webp',
    'patate-douce': 'patate_douce.webp',
    'niebe': 'niebe.webp',
    'arachide': 'arachide.webp',
    'chou': 'chou.webp',
    'carotte': 'carotte.webp',
    'concombre': 'concombre.webp',
    'aubergine': 'aubergine.webp',
    'salade': 'laitue.webp',
    'melon': 'melon.webp',
    'oignon': 'oignon_local.webp',
    'citrouille': 'citrouille.webp',
    'tomate': 'tomate.webp',
    'navet': 'navet.webp',
    'pasteque': 'pasteque.webp',
    'banane': 'banane.webp',
    'mangue': 'mangue.webp',
    'lime': 'lime_de_tahiti.webp',
    'gombo': 'gombo.webp',
    'piment': 'piment.webp',
    'bissap': 'bissap.webp',
    'coton': 'coton.webp',
    'canne-a-sucre': 'canne_a_sucre.webp',
    'sesame': 'sesame.webp',
    'feve': 'feve_verte.webp',
  };
  final file = files[key];
  return file == null ? null : 'assets/images/products/$file';
}

/// Fiche technique de l'application qui correspond à la culture (elle sert à ajouter la culture), si elle existe.
String? calendarGuideSlug(String key) {
  const slugs = {
    'arachide': 'arachide',
    'aubergine': 'aubergine',
    'bissap': 'bissap',
    'carotte': 'carotte',
    'chou': 'chou',
    'gombo': 'gombo',
    'mangue': 'mangue',
    'manioc': 'manioc',
    'mais': 'mais',
    'melon': 'melon',
    'mil': 'mil',
    'niebe': 'niebe',
    'oignon': 'oignon',
    'patate-douce': 'patate-douce',
    'piment': 'piment',
    'pomme-de-terre': 'pomme-de-terre',
    'riz': 'riz-irrigue',
    'sorgho': 'sorgho',
  };
  return slugs[key];
}

const monthNames = [
  'janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre',
];
const monthShort = ['Janv.', 'Févr.', 'Mars', 'Avr.', 'Mai', 'Juin', 'Juil.', 'Août', 'Sept.', 'Oct.', 'Nov.', 'Déc.'];

String categoryLabel(String category) => switch (category) {
      'cereale' => 'Céréales',
      'legume' => 'Légumes',
      'legumineuse' => 'Légumineuses',
      'tubercule' => 'Tubercules',
      'fruit' => 'Fruits',
      'industrielle' => 'Cultures industrielles',
      _ => 'Autres',
    };

/// « 1 sept. » : un repère annuel écrit en français.
String monthDayLabel(MonthDay d) => Fmt.shortDay(DateTime(2026, d.month, d.day));

/// « du 1 sept. au 31 oct. »
String spanLabel(Span span) => 'du ${monthDayLabel(span.start)} au ${monthDayLabel(span.end)}';

/// Période de semis d'une variante, en toutes lettres.
String sowingText(CalendarWindow w) {
  if (w.allYear) return 'Toute l\'année';
  if (w.sow != null) return spanLabel(w.sow!);
  return w.periodText;
}

/// Période de récolte d'une variante, en toutes lettres : celle que la source donne en mots est reprise telle quelle.
String harvestText(CalendarWindow w) {
  if (w.harvest == null) return '';
  return w.periodText.isNotEmpty && w.sow == null ? w.periodText.toLowerCase() : spanLabel(w.harvest!);
}

/// « 90 à 100 jours ».
String? cycleText(CalendarWindow w) {
  final a = w.cycleMin, b = w.cycleMax;
  if (a == null && b == null) return null;
  if (a == null || b == null || a == b) return '${a ?? b} jours';
  return '$a à $b jours';
}

/// Ce que veut dire un type de culture (« hâtive », « tardive »…) : une icône et une phrase courte. `null` si on ne connaît pas le mot.
({IconData icon, String text})? variantInfo(String label) {
  final l = label.toLowerCase();
  if (l.contains('hâtive') || l.contains('hative')) {
    return (icon: Icons.flash_on_rounded, text: 'Semée tôt : elle se récolte avant les autres.');
  }
  if (l.contains('tardive')) {
    return (icon: Icons.hourglass_bottom_rounded, text: 'Semée plus tard dans la saison : elle se récolte plus tard.');
  }
  if (l.contains('pleine saison')) {
    return (icon: Icons.wb_sunny_rounded, text: 'La saison principale : la culture pousse le mieux à cette période.');
  }
  if (l.contains('décrue') || l.contains('decrue')) {
    return (icon: Icons.water_drop_rounded, text: "Semée quand l'eau du fleuve se retire, sur la terre encore humide.");
  }
  if (l.contains('contre saison') || l.contains('contre-saison')) {
    return (
      icon: Icons.water_drop_rounded,
      text: l.contains('chaude')
          ? 'Cultivée avec arrosage pendant la saison sèche et chaude.'
          : 'Cultivée avec arrosage après les pluies.',
    );
  }
  if (l.contains('diéri') || l.contains('dieri')) {
    return (icon: Icons.cloud_rounded, text: 'Sur les terres hautes (diéri) : elle dépend de la pluie.');
  }
  if (l.contains('pluvial')) {
    return (icon: Icons.cloud_rounded, text: "Elle pousse avec l'eau de la pluie, sans arrosage.");
  }
  if (l.contains('humide') || l.contains('hivernage')) {
    return (icon: Icons.cloud_rounded, text: "Pendant la saison des pluies (l'hivernage).");
  }
  if (l.contains('gravitaire')) {
    return (icon: Icons.water_drop_rounded, text: "Arrosée par l'eau qui coule dans des canaux.");
  }
  return null;
}
