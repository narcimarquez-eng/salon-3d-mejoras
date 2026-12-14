import React, { useRef, useState } from 'react';
import { Sliders, Sparkles, Upload, RefreshCw, UserCheck, Smile } from 'lucide-react';
import {
  buildMpfbHuman,
  MPFB_FINE_CONTROLS,
  MPFB_PRESETS,
  parseMhmPreset,
  type MpfbBuildResult,
  type MpfbClothingMode,
  type MpfbExpressions,
  type MpfbHumanParams,
  type MpfbRigType,
} from '../human/mpfbEngine';

interface MpfbHumanPanelProps {
  onGenerated: (result: MpfbBuildResult, params: MpfbHumanParams) => void;
  onLiveExpressionChange?: (expr: MpfbExpressions) => void;
  disabled?: boolean;
}

const DEFAULT_PARAMS: MpfbHumanParams = {
  name: 'Humano_MPFB2',
  gender: 0.5,
  age: 0.46,
  muscle: 0.52,
  weight: 0.48,
  height: 0.54,
  proportions: 0.72,
  race: { african: 0.2, asian: 0.2, caucasian: 0.6 },
  fine: {},
  expressions: { Smile: 0, Frown: 0, BlinkL: 0, BlinkR: 0, BrowsUp: 0, MouthOpen: 0 },
  rigType: 'salon',
  clothing: 'basewear',
  skinTone: 'auto',
  eyeColor: '#3c6e8f',
  shirtColor: '#2b4c7e',
  shortsColor: '#262b34',
  mhcloAssets: [],
};

export function MpfbHumanPanel({
  onGenerated,
  onLiveExpressionChange,
  disabled,
}: MpfbHumanPanelProps) {
  const [params, setParams] = useState<MpfbHumanParams>(DEFAULT_PARAMS);
  const [subSection, setSubSection] = useState<'macro' | 'face' | 'body' | 'expr'>('macro');
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<string>('');
  const [error, setError] = useState<string>('');
  const mhmInputRef = useRef<HTMLInputElement | null>(null);
  const mhcloInputRef = useRef<HTMLInputElement | null>(null);
  const [pendingMhclo, setPendingMhclo] = useState<{ text: string; name: string } | null>(null);

  const applyPreset = (presetId: string) => {
    const p = MPFB_PRESETS.find((x) => x.id === presetId);
    if (!p) return;
    setParams((prev) => ({
      ...DEFAULT_PARAMS,
      rigType: prev.rigType,
      clothing: prev.clothing,
      ...p.params,
      race: { african: 0.2, asian: 0.2, caucasian: 0.6, ...(p.params.race ?? {}) },
      fine: { ...(p.params.fine ?? {}) },
      expressions: { ...DEFAULT_PARAMS.expressions, ...(p.params.expressions ?? {}) },
    }));
    setStatus(`Preset "${p.label}" aplicado.`);
  };

  const randomize = () => {
    const r1 = Math.random();
    const r2 = Math.random();
    const r3 = Math.random();
    const rSum = r1 + r2 + r3 || 1;
    setParams((prev) => ({
      ...prev,
      gender: Number(Math.random().toFixed(2)),
      age: Number((0.2 + Math.random() * 0.72).toFixed(2)),
      muscle: Number((0.15 + Math.random() * 0.8).toFixed(2)),
      weight: Number((0.2 + Math.random() * 0.65).toFixed(2)),
      height: Number((0.2 + Math.random() * 0.7).toFixed(2)),
      proportions: Number((0.45 + Math.random() * 0.5).toFixed(2)),
      race: {
        african: Number((r1 / rSum).toFixed(2)),
        asian: Number((r2 / rSum).toFixed(2)),
        caucasian: Number((r3 / rSum).toFixed(2)),
      },
      fine: {
        cheekbones: Number((Math.random() * 0.6).toFixed(2)),
        noseLength: Number(((Math.random() - 0.5) * 0.8).toFixed(2)),
        jawWidth: Number(((Math.random() - 0.5) * 0.8).toFixed(2)),
        torsoVShape: Number(((Math.random() - 0.5) * 0.8).toFixed(2)),
      },
    }));
  };

  const handleGenerate = async () => {
    setBusy(true);
    setError('');
    setStatus('Cargando y generando humano MPFB2...');
    try {
      const result = await buildMpfbHuman(params);
      onGenerated(result, params);
      setStatus(
        `Listo: ${result.stats.totalTriangles.toLocaleString()} tris, altura ${result.stats.heightMeters}m, rig ${result.rigType} (${result.stats.boneCount} huesos)`
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStatus('');
    } finally {
      setBusy(false);
    }
  };

  const handleMhmUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    const parsed = parseMhmPreset(text);
    setParams((prev) => ({
      ...prev,
      ...parsed,
      race: { ...(prev.race ?? {}), ...(parsed.race ?? {}) },
      fine: { ...(prev.fine ?? {}), ...(parsed.fine ?? {}) },
    }));
    setStatus(`Archivo .mhm cargado (${file.name}). Pulsa "Generar Humano MPFB2".`);
    e.target.value = '';
  };

  const handleMhcloUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? []);
    if (files.length === 0) return;
    const mhcloFile = files.find((f) => f.name.toLowerCase().endsWith('.mhclo'));
    const objFile = files.find((f) => f.name.toLowerCase().endsWith('.obj'));
    if (mhcloFile && objFile) {
      const [mhcloText, objText] = await Promise.all([mhcloFile.text(), objFile.text()]);
      const garName = mhcloFile.name.replace(/\.mhclo$/i, '');
      setParams((prev) => ({
        ...prev,
        mhcloAssets: [
          ...(prev.mhcloAssets ?? []),
          { name: garName, mhcloText, objText, color: prev.shirtColor || '#3b4a5e' },
        ],
      }));
      setPendingMhclo(null);
      setStatus(`Prenda .mhclo "${garName}" añadida.`);
    } else if (mhcloFile && !objFile) {
      const text = await mhcloFile.text();
      setPendingMhclo({ text, name: mhcloFile.name.replace(/\.mhclo$/i, '') });
      setStatus(`Cargado ${mhcloFile.name}. Selecciona ahora su archivo .obj correspondiente.`);
    } else if (objFile && pendingMhclo) {
      const objText = await objFile.text();
      setParams((prev) => ({
        ...prev,
        mhcloAssets: [
          ...(prev.mhcloAssets ?? []),
          {
            name: pendingMhclo.name,
            mhcloText: pendingMhclo.text,
            objText,
            color: prev.shirtColor || '#3b4a5e',
          },
        ],
      }));
      setStatus(`Prenda .mhclo "${pendingMhclo.name}" vinculada con ${objFile.name}.`);
      setPendingMhclo(null);
    } else {
      setError('Selecciona un par (.mhclo + .obj) para ajustar ropa personalizada.');
    }
    e.target.value = '';
  };

  const updateExpr = (key: keyof MpfbExpressions, val: number) => {
    const nextExpr = { ...(params.expressions ?? {}), [key]: val };
    setParams((prev) => ({ ...prev, expressions: nextExpr }));
    onLiveExpressionChange?.(nextExpr);
  };

  const renderSlider = (
    label: string,
    value: number,
    min: number,
    max: number,
    step: number,
    onChange: (v: number) => void,
    unit = ''
  ) => (
    <div key={label} className="space-y-1">
      <div className="flex justify-between text-[11px] text-slate-300">
        <span>{label}</span>
        <span className="font-mono text-cyan-300">
          {value.toFixed(2)}
          {unit}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled || busy}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className="w-full accent-cyan-400 cursor-pointer h-1.5 bg-slate-800 rounded-lg"
      />
    </div>
  );

  return (
    <div className="space-y-3 text-xs text-slate-200">
      <div className="rounded-lg border border-cyan-500/30 bg-cyan-950/20 p-2.5">
        <div className="flex items-center justify-between gap-2 mb-2">
          <span className="font-semibold text-cyan-300 flex items-center gap-1.5">
            <UserCheck className="w-3.5 h-3.5" /> MakeHuman / MPFB2 (CC0 1.0)
          </span>
          <button
            type="button"
            onClick={randomize}
            disabled={disabled || busy}
            className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-[11px] flex items-center gap-1 text-slate-200"
          >
            <RefreshCw className="w-3 h-3" /> Aleatorio
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {MPFB_PRESETS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => applyPreset(p.id)}
              disabled={disabled || busy}
              className="px-2 py-1 rounded bg-slate-800/90 hover:bg-cyan-800/60 border border-slate-700 hover:border-cyan-500/50 text-[11px] transition"
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      {/* Selector de subsecciones */}
      <div className="grid grid-cols-4 gap-1 bg-slate-900 p-1 rounded-lg border border-slate-800">
        {(
          [
            ['macro', 'Macro'],
            ['face', 'Cara'],
            ['body', 'Cuerpo'],
            ['expr', 'Expresión'],
          ] as const
        ).map(([id, lbl]) => (
          <button
            key={id}
            type="button"
            onClick={() => setSubSection(id)}
            className={`py-1.5 rounded text-[11px] font-medium transition ${
              subSection === id
                ? 'bg-cyan-600 text-white'
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
            }`}
          >
            {lbl}
          </button>
        ))}
      </div>

      {subSection === 'macro' && (
        <div className="space-y-2.5 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
          {renderSlider('Género (Fem ↔ Masc)', params.gender ?? 0.5, 0, 1, 0.01, (v) =>
            setParams((p) => ({ ...p, gender: v }))
          )}
          {renderSlider('Edad (Bebé → Niño → Joven → Mayor)', params.age ?? 0.46, 0, 1, 0.01, (v) =>
            setParams((p) => ({ ...p, age: v }))
          )}
          {renderSlider('Musculatura', params.muscle ?? 0.5, 0, 1, 0.01, (v) =>
            setParams((p) => ({ ...p, muscle: v }))
          )}
          {renderSlider('Peso / Complexión', params.weight ?? 0.5, 0, 1, 0.01, (v) =>
            setParams((p) => ({ ...p, weight: v }))
          )}
          {renderSlider('Altura', params.height ?? 0.54, 0, 1, 0.01, (v) =>
            setParams((p) => ({ ...p, height: v }))
          )}
          {renderSlider('Proporciones', params.proportions ?? 0.72, 0, 1, 0.01, (v) =>
            setParams((p) => ({ ...p, proportions: v }))
          )}

          <div className="pt-1 border-t border-slate-800 space-y-2">
            <div className="text-[11px] font-medium text-slate-400 flex items-center gap-1">
              <Sliders className="w-3 h-3" /> Rasgos étnicos (mezcla)
            </div>
            {renderSlider('Caucásico', params.race?.caucasian ?? 0.6, 0, 1, 0.01, (v) =>
              setParams((p) => ({ ...p, race: { ...p.race, caucasian: v } }))
            )}
            {renderSlider('Africano', params.race?.african ?? 0.2, 0, 1, 0.01, (v) =>
              setParams((p) => ({ ...p, race: { ...p.race, african: v } }))
            )}
            {renderSlider('Asiático', params.race?.asian ?? 0.2, 0, 1, 0.01, (v) =>
              setParams((p) => ({ ...p, race: { ...p.race, asian: v } }))
            )}
          </div>
        </div>
      )}

      {subSection === 'face' && (
        <div className="space-y-2.5 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800 max-h-60 overflow-y-auto">
          {MPFB_FINE_CONTROLS.filter((c) => c.category === 'Cara').map((ctrl) =>
            renderSlider(
              ctrl.label,
              params.fine?.[ctrl.key] ?? 0,
              ctrl.min,
              ctrl.max,
              0.02,
              (v) =>
                setParams((p) => ({
                  ...p,
                  fine: { ...(p.fine ?? {}), [ctrl.key]: v },
                }))
            )
          )}
        </div>
      )}

      {subSection === 'body' && (
        <div className="space-y-2.5 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
          {MPFB_FINE_CONTROLS.filter((c) => c.category === 'Cuerpo').map((ctrl) =>
            renderSlider(
              ctrl.label,
              params.fine?.[ctrl.key] ?? 0,
              ctrl.min,
              ctrl.max,
              0.02,
              (v) =>
                setParams((p) => ({
                  ...p,
                  fine: { ...(p.fine ?? {}), [ctrl.key]: v },
                }))
            )
          )}
        </div>
      )}

      {subSection === 'expr' && (
        <div className="space-y-2.5 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
          <div className="text-[11px] text-slate-400 flex items-center gap-1">
            <Smile className="w-3.5 h-3.5 text-cyan-400" /> Morph Targets en tiempo real (exportables a GLB)
          </div>
          {renderSlider('Sonrisa (Smile)', params.expressions?.Smile ?? 0, 0, 1, 0.02, (v) =>
            updateExpr('Smile', v)
          )}
          {renderSlider('Ceño / Triste (Frown)', params.expressions?.Frown ?? 0, 0, 1, 0.02, (v) =>
            updateExpr('Frown', v)
          )}
          {renderSlider('Parpadeo Izq (BlinkL)', params.expressions?.BlinkL ?? 0, 0, 1, 0.02, (v) =>
            updateExpr('BlinkL', v)
          )}
          {renderSlider('Parpadeo Der (BlinkR)', params.expressions?.BlinkR ?? 0, 0, 1, 0.02, (v) =>
            updateExpr('BlinkR', v)
          )}
          {renderSlider('Cejas arriba (BrowsUp)', params.expressions?.BrowsUp ?? 0, 0, 1, 0.02, (v) =>
            updateExpr('BrowsUp', v)
          )}
          {renderSlider('Boca abierta (MouthOpen)', params.expressions?.MouthOpen ?? 0, 0, 1, 0.02, (v) =>
            updateExpr('MouthOpen', v)
          )}
        </div>
      )}

      {/* Opciones de Rig, Ropa y Colores */}
      <div className="grid grid-cols-2 gap-2 bg-slate-900/60 p-2.5 rounded-lg border border-slate-800">
        <div>
          <label className="block text-[10px] text-slate-400 mb-1">Esqueleto / Rig</label>
          <select
            value={params.rigType ?? 'salon'}
            disabled={disabled || busy}
            onChange={(e) => setParams((p) => ({ ...p, rigType: e.target.value as MpfbRigType }))}
            className="w-full bg-slate-800 border border-slate-700 rounded px-2 py-1 text-xs text-slate-100"
          >
            <option value="salon">Salón 3D (19 huesos + animaciones)</option>
            <option value="mixamo">Mixamo (52 huesos)</option>
            <option value="game_engine">Game Engine / UE (53 huesos)</option>
            <option value="none">Sin esqueleto (estático)</option>
          </select>
        </div>
        <div>
          <label className="block text-[10px] text-slate-400 mb-1">Vestimenta</label>
          <select
            value={params.clothing ?? 'basewear'}
            disabled={disabled || busy}
            onChange={(e) =>
              setParams((p) => ({ ...p, clothing: e.target.value as MpfbClothingMode }))
            }
            className="w-full bg-slate-800 border border-slate-700 rounded px-2 py-1 text-xs text-slate-100"
          >
            <option value="basewear">Top + Shorts procedural</option>
            <option value="none">Sin ropa base (anatómico)</option>
          </select>
        </div>
        <div>
          <label className="block text-[10px] text-slate-400 mb-1">Tono de piel</label>
          <select
            value={params.skinTone ?? 'auto'}
            disabled={disabled || busy}
            onChange={(e) => setParams((p) => ({ ...p, skinTone: e.target.value }))}
            className="w-full bg-slate-800 border border-slate-700 rounded px-2 py-1 text-xs text-slate-100"
          >
            <option value="auto">Automático según mezcla</option>
            <option value="light">Claro</option>
            <option value="medium">Medio</option>
            <option value="tan">Bronceado</option>
            <option value="dark">Oscuro</option>
          </select>
        </div>
        <div className="flex items-end gap-1.5">
          <label className="flex-1 text-[10px] text-slate-400">
            Ojos
            <input
              type="color"
              value={params.eyeColor ?? '#3c6e8f'}
              onChange={(e) => setParams((p) => ({ ...p, eyeColor: e.target.value }))}
              className="mt-0.5 block w-full h-6 rounded bg-slate-800 border border-slate-700 cursor-pointer"
            />
          </label>
          <label className="flex-1 text-[10px] text-slate-400">
            Top
            <input
              type="color"
              value={params.shirtColor ?? '#2b4c7e'}
              onChange={(e) => setParams((p) => ({ ...p, shirtColor: e.target.value }))}
              className="mt-0.5 block w-full h-6 rounded bg-slate-800 border border-slate-700 cursor-pointer"
            />
          </label>
          <label className="flex-1 text-[10px] text-slate-400">
            Short
            <input
              type="color"
              value={params.shortsColor ?? '#262b34'}
              onChange={(e) => setParams((p) => ({ ...p, shortsColor: e.target.value }))}
              className="mt-0.5 block w-full h-6 rounded bg-slate-800 border border-slate-700 cursor-pointer"
            />
          </label>
        </div>
      </div>

      {/* Carga .mhm y .mhclo */}
      <div className="flex gap-2">
        <input
          ref={mhmInputRef}
          type="file"
          accept=".mhm,.txt"
          className="hidden"
          onChange={handleMhmUpload}
        />
        <input
          ref={mhcloInputRef}
          type="file"
          multiple
          accept=".mhclo,.obj"
          className="hidden"
          onChange={handleMhcloUpload}
        />
        <button
          type="button"
          disabled={disabled || busy}
          onClick={() => mhmInputRef.current?.click()}
          className="flex-1 py-1.5 px-2 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 flex items-center justify-center gap-1.5 text-[11px]"
        >
          <Upload className="w-3 h-3" /> Importar .mhm
        </button>
        <button
          type="button"
          disabled={disabled || busy}
          onClick={() => mhcloInputRef.current?.click()}
          className="flex-1 py-1.5 px-2 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 flex items-center justify-center gap-1.5 text-[11px]"
        >
          <Upload className="w-3 h-3" /> Ropa .mhclo ({params.mhcloAssets?.length ?? 0})
        </button>
      </div>

      {error && (
        <div className="rounded bg-rose-950/60 border border-rose-500/40 px-2.5 py-1.5 text-[11px] text-rose-200">
          {error}
        </div>
      )}
      {status && (
        <div className="rounded bg-slate-900 border border-slate-700 px-2.5 py-1.5 text-[11px] text-cyan-200">
          {status}
        </div>
      )}

      <button
        type="button"
        onClick={handleGenerate}
        disabled={disabled || busy}
        className="w-full py-2.5 px-3 rounded-lg bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 disabled:opacity-50 font-semibold text-white flex items-center justify-center gap-2 shadow-lg"
      >
        <Sparkles className="w-4 h-4" />
        {busy ? 'Generando humano MPFB2...' : 'Generar Humano MPFB2'}
      </button>
    </div>
  );
}
