import { useState } from 'react'
import { Cpu, Palette, Save, Settings } from 'lucide-react'

export type ThemeKey = 'cyberpunk' | 'emerald' | 'ocean'
export type FontKey = 'Outfit' | 'Inter' | 'Fira Code'

interface SettingsAndEncodingViewProps {
  theme: ThemeKey
  font: FontKey
  glowEnabled: boolean
  onChangeTheme: (t: ThemeKey) => void
  onChangeFont: (f: FontKey) => void
  onToggleGlow: (v: boolean) => void
  onNotify: (msg: string) => void
}

export function SettingsAndEncodingView({
  theme,
  font,
  glowEnabled,
  onChangeTheme,
  onChangeFont,
  onToggleGlow,
  onNotify,
}: SettingsAndEncodingViewProps) {
  const [prefix, setPrefix] = useState(() => localStorage.getItem('enc_prefix') || 'ACME')
  const [separator, setSeparator] = useState(() => localStorage.getItem('enc_sep') || '-')
  const [includeYear, setIncludeYear] = useState(() => localStorage.getItem('enc_year') !== 'false')

  function saveEncoding() {
    localStorage.setItem('enc_prefix', prefix)
    localStorage.setItem('enc_sep', separator)
    localStorage.setItem('enc_year', String(includeYear))
    onNotify('Preconfiguración de codificación guardada en el navegador.')
  }

  const previewCode = [prefix.toUpperCase() || 'ORG', 'LEG', includeYear ? '2026' : null, '001']
    .filter(Boolean)
    .join(separator)

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
        <Settings size={22} color="#a855f7" /> Preferencias y Configuración de Codificación
      </h2>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
        <div className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
            <Palette size={17} color="#a855f7" /> Apariencia y Accesibilidad (Persistente)
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 12, color: '#8f9cae', marginBottom: 6 }}>Tema Visual</label>
            <div style={{ display: 'flex', gap: 8 }}>
              {(
                [
                  ['cyberpunk', 'Cyberpunk Violet'],
                  ['emerald', 'Emerald Matrix'],
                  ['ocean', 'Ocean Blue'],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => onChangeTheme(key)}
                  className={theme === key ? 'btn-primary' : 'btn-ghost'}
                  style={{ flex: 1, padding: '8px 10px', fontSize: 12 }}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 12, color: '#8f9cae', marginBottom: 6 }}>Tipografía del Sistema</label>
            <select
              className="input-dark"
              value={font}
              onChange={(e) => onChangeFont(e.target.value as FontKey)}
            >
              <option value="Outfit">Outfit (Moderna)</option>
              <option value="Inter">Inter (Corporativa)</option>
              <option value="Fira Code">Fira Code (Consola)</option>
            </select>
          </div>

          <label style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 14, cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={glowEnabled}
              onChange={(e) => onToggleGlow(e.target.checked)}
            />
            Activar efectos de brillo Neón / Glassmorphism
          </label>
        </div>

        <div className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
            <Cpu size={17} color="#38bdf8" /> Regla de Codificación Documental
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 12, color: '#8f9cae', marginBottom: 4 }}>Prefijo Organizacional</label>
            <input className="input-dark" value={prefix} onChange={(e) => setPrefix(e.target.value)} />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 12, color: '#8f9cae', marginBottom: 4 }}>Separador</label>
            <select className="input-dark" value={separator} onChange={(e) => setSeparator(e.target.value)}>
              <option value="-">Guion (-)</option>
              <option value="_">Guion bajo (_)</option>
              <option value="/">Barra (/)</option>
            </select>
          </div>

          <label style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13, cursor: 'pointer' }}>
            <input type="checkbox" checked={includeYear} onChange={(e) => setIncludeYear(e.target.checked)} />
            Incluir año en el código generado
          </label>

          <div style={{ padding: 12, borderRadius: 8, background: 'rgba(255,255,255,0.03)', fontSize: 13 }}>
            Vista previa: <strong style={{ color: '#c084fc', fontFamily: 'monospace' }}>{previewCode}</strong>
          </div>

          <button type="button" className="btn-primary" style={{ padding: '9px 14px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }} onClick={saveEncoding}>
            <Save size={15} /> Guardar Codificación
          </button>
        </div>
      </div>
    </div>
  )
}
