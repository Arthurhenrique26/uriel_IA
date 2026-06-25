import { AssistantConsole } from "@/components/assistant-console";
import { URIEL_BRAND } from "@/lib/uriel";

const highlights = [
  "Voz e automacao integradas",
  "Interface web moderna com Tailwind",
  "Base pronta para Next.js App Router",
  "API Python preservada como backend",
];

export default function HomePage() {
  return (
    <main className="mx-auto min-h-screen w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <section className="overflow-hidden rounded-[2rem] border border-white/10 bg-white/5 p-6 shadow-soft backdrop-blur-2xl">
        <div className="grid gap-8 xl:grid-cols-[1.05fr_0.95fr] xl:items-center">
          <div className="space-y-6">
            <div className="flex flex-wrap items-center gap-3">
              <div className="inline-flex items-center gap-2 rounded-full border border-accent-400/20 bg-accent-400/10 px-4 py-2 text-xs font-medium uppercase tracking-[0.3em] text-accent-300">
                Uriel
              </div>
              <span className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-xs uppercase tracking-[0.25em] text-slate-300">
                Nova interface
              </span>
            </div>
            <div className="space-y-4">
              <h1 className="max-w-3xl text-4xl font-semibold tracking-tight text-white sm:text-5xl">
                Um assistente local com visual mais limpo, fluxo moderno e base para evoluir sem remendo.
              </h1>
              <p className="max-w-2xl text-base leading-7 text-slate-300 sm:text-lg">
                {URIEL_BRAND.description} O frontend novo usa Next.js, Tailwind e uma estrutura pronta para separar
                interface, estado e integrações.
              </p>
            </div>

            <div className="flex flex-wrap gap-3">
              {highlights.map((item) => (
                <span
                  key={item}
                  className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm text-slate-200"
                >
                  {item}
                </span>
              ))}
            </div>
          </div>

          <div className="grid gap-4 rounded-[1.75rem] border border-white/10 bg-canvas-900/70 p-5 shadow-glow">
            <div className="rounded-3xl border border-white/10 bg-canvas-800/70 p-4">
              <p className="text-xs uppercase tracking-[0.3em] text-slate-400">Stack</p>
              <div className="mt-3 grid gap-2 text-sm text-slate-200 sm:grid-cols-2">
                <span>Next.js App Router</span>
                <span>Tailwind CSS</span>
                <span>TypeScript</span>
                <span>FastAPI backend</span>
              </div>
            </div>
            <div className="rounded-3xl border border-accent-400/15 bg-gradient-to-br from-accent-400/10 to-info-400/10 p-4">
              <p className="text-xs uppercase tracking-[0.3em] text-accent-200">Direcao visual</p>
              <p className="mt-3 text-sm leading-6 text-slate-200">
                Painel escuro com vidro, contraste alto, acentos ciano/azuis e componentes mais editoriais.
              </p>
            </div>
            <div className="rounded-3xl border border-white/10 bg-white/5 p-4">
              <p className="text-xs uppercase tracking-[0.3em] text-slate-400">Fluxo</p>
              <p className="mt-3 text-sm leading-6 text-slate-200">
                O backend continua em Python, mas a experiencia principal passa a ser web-first, com possibilidade de
                empacotar depois em Tauri.
              </p>
            </div>
          </div>
        </div>
      </section>

      <div className="mt-6">
        <AssistantConsole />
      </div>
    </main>
  );
}
