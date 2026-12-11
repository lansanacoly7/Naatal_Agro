import { CloudRain, Droplets, Lightbulb, Thermometer, Wind } from 'lucide-react';
import { useApi } from '../core/useApi';
import { date } from '../core/format';
import { ErrorState, Spinner } from '../components/ui';

interface Day { date: string; temperature_max: number; temperature_min: number; rainfall: number; rain_probability: number | null; wind_speed: number; description: string }
interface Zone {
  plots: string[]; available: boolean; message?: string; advice?: string[];
  current?: { temperature: number; humidity: number | null; wind_speed: number; description: string; observed_at: string };
  forecast?: Day[]; source?: { name?: string } | string;
}

export default function WeatherPage() {
  const zones = useApi<Zone[]>('/enterprise/weather/');

  return (
    <>
      <div className="page-head">
        <div><h1>Météo des parcelles</h1><p>Météo réelle et prévisions sur 5 jours, par groupe de parcelles proches.</p></div>
      </div>
      {!zones.data ? (
        <div className="card">{zones.error ? <ErrorState message={zones.error} onRetry={zones.reload} /> : <Spinner label="Interrogation du service météo…" />}</div>
      ) : !zones.data.length ? (
        <div className="card" style={{ padding: 20 }}>Placez vos parcelles sur la carte (page Parcelles) pour voir leur météo.</div>
      ) : (
        <div className="dash">
          {zones.data.map((z, i) => (
            <section key={i} className="card" style={{ padding: 20 }}>
              <h2>{z.plots.length > 3 ? `${z.plots.slice(0, 3).join(', ')} et ${z.plots.length - 3} autre(s)` : z.plots.join(', ')}</h2>
              {!z.available || !z.current ? <p className="muted">{z.message || 'Météo indisponible pour le moment.'}</p> : (
                <>
                  <p style={{ display: 'flex', gap: 18, flexWrap: 'wrap', margin: '10px 0' }}>
                    <span><Thermometer size={16} /> <strong>{Math.round(z.current.temperature)} °C</strong> · {z.current.description}</span>
                    {z.current.humidity !== null && <span><Droplets size={16} /> {z.current.humidity} % d'humidité</span>}
                    <span><Wind size={16} /> {Math.round(z.current.wind_speed)} km/h</span>
                  </p>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: 10 }}>
                    {(z.forecast || []).map((d) => (
                      <div key={d.date} className="card" style={{ padding: 12, boxShadow: 'none' }}>
                        <strong>{date(d.date)}</strong>
                        <div className="small">{d.description}</div>
                        <div>{Math.round(d.temperature_min)}° / <strong>{Math.round(d.temperature_max)}°</strong></div>
                        <div className="small" style={{ color: d.rainfall >= 5 ? 'var(--series-revenue)' : undefined }}>
                          <CloudRain size={14} /> {d.rainfall} mm{d.rain_probability !== null ? ` (${d.rain_probability} %)` : ''}
                        </div>
                      </div>
                    ))}
                  </div>
                  {!!z.advice?.length && (
                    <ul style={{ marginTop: 12, paddingLeft: 0, listStyle: 'none' }}>
                      {z.advice.map((a) => <li key={a} style={{ display: 'flex', gap: 8, marginTop: 6 }}><Lightbulb size={16} style={{ flexShrink: 0 }} /> {a}</li>)}
                    </ul>
                  )}
                </>
              )}
            </section>
          ))}
          <p className="muted small">Source : Open-Meteo (données réelles, mises à jour toutes les 15 minutes).</p>
        </div>
      )}
    </>
  );
}
