"""
Modélisation réaliste du trafic routier au Sénégal.

Les calculateurs d'itinéraires théoriques (type OSRM) estiment les temps de trajet sur une base de vitesse maximale
à vide (ex. 50 km/h en ville, 70-90 km/h sur voies rapides). Au Sénégal, et particulièrement dans l'agglomération de Dakar
(Keur Massar, Pikine, Guédiawaye, Rufisque, Dakar-Centre) ainsi qu'aux abords des marchés populaires :
- Les embouteillages aux heures de pointe (07h-10h le matin, 16h30-20h30 le soir) divisent la vitesse moyenne par 2,5 à 3,5.
- La traversée d'intersections saturées, les ralentisseurs, le transport informel (cars rapides, taxis clandos) et les
  zones marchandes créent une friction systématique même hors heures de pointe.
- Le dernier kilomètre à l'approche directe d'un marché populaire s'effectue au pas en journée.

Ce module ajuste le temps théorique OSRM pour fournir :
- une durée estimée réaliste (`minutes`),
- une fourchette basse/haute (`minutes_min`, `minutes_max`),
- un niveau de trafic qualifié (`traffic_level`: 'fluid', 'moderate', 'heavy'),
- un libellé compréhensible (`traffic_label`),
- un statut d'explication contextuel (`traffic_status`),
- le retard estimé lié à la circulation (`delay_minutes`).
"""
from datetime import datetime, timezone


def in_dakar_agglomeration(lat: float, lon: float) -> bool:
    """Détecte si un point se situe dans l'agglomération de Dakar (presqu'île jusqu'à Rufisque/Diamniadio)."""
    return 14.62 <= lat <= 14.86 and -17.55 <= lon <= -17.15


def in_regional_urban_zone(lat: float, lon: float) -> bool:
    """Détecte si un point se situe dans un pôle urbain régional sénégalais."""
    zones = [
        # Thiès
        (14.74, 14.86, -17.00, -16.86),
        # Kaolack
        (14.08, 14.22, -16.15, -16.00),
        # Saint-Louis
        (15.96, 16.10, -16.54, -16.42),
        # Touba / Mbacké
        (14.78, 14.94, -15.95, -15.80),
        # Ziguinchor
        (12.52, 12.64, -16.34, -16.20),
    ]
    return any(min_lat <= lat <= max_lat and min_lon <= lon <= max_lon for min_lat, max_lat, min_lon, max_lon in zones)


def estimate_car_traffic(
    origin: tuple[float, float],
    destination: tuple[float, float],
    distance_km: float,
    free_flow_minutes: int,
    at_time: datetime | None = None,
) -> dict:
    """
    Calcule le temps de trajet réaliste en voiture en tenant compte du trafic sénégalais.
    """
    if at_time is None:
        at_time = datetime.now(timezone.utc)

    orig_lat, orig_lon = origin
    dest_lat, dest_lon = destination

    is_dakar = in_dakar_agglomeration(orig_lat, orig_lon) or in_dakar_agglomeration(dest_lat, dest_lon)
    is_regional_urban = in_regional_urban_zone(orig_lat, orig_lon) or in_regional_urban_zone(dest_lat, dest_lon)

    weekday = at_time.weekday()  # 0=Lundi, 6=Dimanche
    hour = at_time.hour + at_time.minute / 60.0

    if weekday < 5:  # Lundi à Vendredi
        if 7.0 <= hour < 9.5:
            # Pointe du matin
            coeff, low_c, high_c = (2.8, 2.3, 3.5) if is_dakar else ((1.8, 1.5, 2.2) if is_regional_urban else (1.35, 1.2, 1.5))
            label = "Trafic dense (pointe du matin)"
            level = "heavy" if is_dakar else "moderate"
            status = "Forts ralentissements sur les axes de banlieue et échangeurs" if is_dakar else "Circulation chargée aux carrefours urbains"
        elif 9.5 <= hour < 12.5:
            # Matinée active
            coeff, low_c, high_c = (2.1, 1.7, 2.6) if is_dakar else ((1.5, 1.3, 1.8) if is_regional_urban else (1.3, 1.15, 1.45))
            label = "Trafic modéré"
            level = "moderate"
            status = "Ralentissements réguliers et forte activité marchande" if is_dakar else "Circulation modérée"
        elif 12.5 <= hour < 15.0:
            # Mi-journée (particulièrement chargée le vendredi)
            is_friday = (weekday == 4)
            if is_friday:
                coeff, low_c, high_c = (2.6, 2.1, 3.2) if is_dakar else ((1.9, 1.5, 2.3) if is_regional_urban else (1.35, 1.2, 1.5))
                label = "Trafic dense (vendredi & marchés)"
                level = "heavy" if is_dakar else "moderate"
                status = "Forte affluence autour des marchés et grandes artères"
            else:
                coeff, low_c, high_c = (2.0, 1.6, 2.5) if is_dakar else ((1.5, 1.3, 1.8) if is_regional_urban else (1.3, 1.15, 1.45))
                label = "Trafic modéré"
                level = "moderate"
                status = "Circulation régulière avec points de friction habituels"
        elif 15.0 <= hour < 16.5:
            # Début d'après-midi
            coeff, low_c, high_c = (1.9, 1.5, 2.3) if is_dakar else ((1.4, 1.2, 1.7) if is_regional_urban else (1.25, 1.15, 1.4))
            label = "Trafic modéré"
            level = "moderate"
            status = "Circulation normale avec ralentissements ponctuels"
        elif 16.5 <= hour < 20.5:
            # Pointe du soir (retours du travail et fermetures)
            coeff, low_c, high_c = (3.0, 2.4, 3.7) if is_dakar else ((1.9, 1.6, 2.3) if is_regional_urban else (1.35, 1.2, 1.55))
            label = "Trafic très dense (pointe du soir)"
            level = "heavy"
            status = "Embouteillages majeurs en banlieue et sorties de ville" if is_dakar else "Circulation dense aux abords du centre"
        elif 20.5 <= hour < 23.0:
            # Soirée
            coeff, low_c, high_c = (1.55, 1.3, 1.8) if is_dakar else ((1.35, 1.2, 1.5) if is_regional_urban else (1.2, 1.1, 1.3))
            label = "Trafic fluide à modéré"
            level = "moderate" if is_dakar else "fluid"
            status = "Circulation en cours de décongestion"
        else:
            # Nuit (23h à 07h)
            coeff, low_c, high_c = (1.25, 1.1, 1.4) if is_dakar else ((1.2, 1.05, 1.35) if is_regional_urban else (1.15, 1.0, 1.25))
            label = "Trafic fluide"
            level = "fluid"
            status = "Circulation nocturne dégagée (vitesse adaptée aux ralentisseurs)"
    elif weekday == 5:  # Samedi
        if 8.5 <= hour < 19.5:
            coeff, low_c, high_c = (2.3, 1.8, 2.9) if is_dakar else ((1.7, 1.4, 2.1) if is_regional_urban else (1.3, 1.15, 1.45))
            label = "Trafic dense (marchés du samedi)"
            level = "heavy" if is_dakar else "moderate"
            status = "Forte affluence commerciale et abords de marchés encombrés"
        else:
            coeff, low_c, high_c = (1.35, 1.15, 1.55) if is_dakar else ((1.2, 1.05, 1.35) if is_regional_urban else (1.15, 1.0, 1.25))
            label = "Trafic fluide"
            level = "fluid"
            status = "Circulation fluide"
    else:  # Dimanche
        if 10.0 <= hour < 20.0:
            coeff, low_c, high_c = (1.6, 1.3, 1.9) if is_dakar else ((1.35, 1.15, 1.55) if is_regional_urban else (1.2, 1.05, 1.35))
            label = "Trafic modéré"
            level = "moderate" if is_dakar else "fluid"
            status = "Circulation dominicale fluide"
        else:
            coeff, low_c, high_c = (1.2, 1.05, 1.35) if is_dakar else ((1.15, 1.0, 1.25) if is_regional_urban else (1.1, 1.0, 1.2))
            label = "Trafic fluide"
            level = "fluid"
            status = "Circulation de nuit fluide"

    # Friction terminale d'approche marché (déchargements, piétons, taxis) en journée
    market_friction = 0
    if 7.0 <= hour < 20.0:
        market_friction = 4 if is_dakar else (2 if is_regional_urban else 1)

    est_minutes = max(1, round(free_flow_minutes * coeff + market_friction))
    min_minutes = max(1, round(free_flow_minutes * low_c + (market_friction * 0.7)))
    max_minutes = max(est_minutes + 2, round(free_flow_minutes * high_c + (market_friction * 1.3)))

    # Vitesse maximale physiquement réaliste dans l'agglomération dakaroise aux heures de pointe
    if is_dakar and (7.0 <= hour < 9.5 or 16.5 <= hour < 20.5) and distance_km > 0:
        max_speed = 20.0  # km/h
        min_time_by_speed = round((distance_km / max_speed) * 60)
        if est_minutes < min_time_by_speed:
            diff = min_time_by_speed - est_minutes
            est_minutes = min_time_by_speed
            min_minutes += diff
            max_minutes += diff

    delay = max(0, est_minutes - free_flow_minutes)

    return {
        'minutes': est_minutes,
        'minutes_free_flow': free_flow_minutes,
        'minutes_min': min_minutes,
        'minutes_max': max_minutes,
        'traffic_level': level,
        'traffic_label': label,
        'traffic_status': status,
        'delay_minutes': delay,
    }

