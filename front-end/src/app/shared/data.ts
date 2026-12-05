import { Component, ElementRef, computed, input, linkedSignal, model, signal, viewChild } from '@angular/core';
import { Icon } from './icon';

const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
const SEMANA = [['D', 'domingo'], ['S', 'segunda'], ['T', 'terça'], ['Q', 'quarta'], ['Q', 'quinta'], ['S', 'sexta'], ['S', 'sábado']];

/** Date local → "aaaa-mm-dd" (o formato que a API e o <input type="date"> usam). */
function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
function deIso(v: string | null | undefined): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v ?? '');
  return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
}
/** "aaaa-mm-dd" → "dd/mm/aaaa". */
function paraTexto(v: string | null | undefined): string {
  const d = deIso(v);
  return d ? `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}` : '';
}

let proximoId = 0;

/**
 * Campo de data no estilo do PAM (no lugar do <input type="date">, cujo calendário o navegador desenha sem estilo).
 * Dá para digitar (dd/mm/aaaa, as barras entram sozinhas) ou escolher no calendário.
 * `valor` é "aaaa-mm-dd" ou "" (vazio). `prefixo` é o rótulo curto dentro da caixa ("De", "Até").
 * Calendário: setas andam um dia/semana, PageUp/PageDown um mês, Enter escolhe, Esc fecha.
 */
@Component({
  selector: 'app-data',
  imports: [Icon],
  host: {
    '(document:pointerdown)': 'cliqueFora($event)',
    '(window:resize)': 'fechar(false)',
    '(window:scroll)': 'aoRolar($event)',
  },
  template: `
    <div class="input campo" [class.aberto]="aberto()">
      @if (prefixo()) { <span class="small mut" aria-hidden="true">{{ prefixo() }}</span> }
      <input #texto [id]="idCampo() ?? null" inputmode="numeric" maxlength="10" placeholder="dd/mm/aaaa" autocomplete="off"
        [attr.aria-label]="idCampo() ? null : (rotulo() || prefixo())" [value]="digitado()" [disabled]="desativado()"
        (input)="digitar($any($event.target))" (blur)="sairDoTexto()" (keydown.enter)="sairDoTexto()" (keydown.alt.arrowdown)="abrir()" />
      <button #botao type="button" class="abrir" [disabled]="desativado()" [attr.aria-label]="'Abrir calendário' + (rotulo() || prefixo() ? ' (' + (rotulo() || prefixo()) + ')' : '')"
        aria-haspopup="dialog" [attr.aria-expanded]="aberto()" (click)="aberto() ? fechar(true) : abrir()">
        <app-icon name="calendar" [size]="16" />
      </button>
    </div>
    @if (aberto()) {
      <div #painel class="cal" role="dialog" [attr.aria-label]="'Escolher data' + (rotulo() || prefixo() ? ': ' + (rotulo() || prefixo()) : '')"
        [style.top.px]="pos().top" [style.bottom.px]="pos().bottom" [style.left.px]="pos().left" (keydown)="tecla($event)">
        <div class="cab">
          <button type="button" class="icon-btn" aria-label="Mês anterior" (click)="mudarMes(-1)"><app-icon name="chevron-left" [size]="18" /></button>
          <span class="mes" aria-live="polite">{{ tituloMes() }}</span>
          <button type="button" class="icon-btn" aria-label="Próximo mês" (click)="mudarMes(1)"><app-icon name="chevron-right" [size]="18" /></button>
        </div>
        <table role="grid" [attr.aria-label]="tituloMes()">
          <thead><tr>@for (s of semana; track $index) { <th scope="col"><abbr [title]="s[1]">{{ s[0] }}</abbr></th> }</tr></thead>
          <tbody>
            @for (linha of grade(); track $index) {
              <tr>
                @for (d of linha; track d.iso) {
                  <td>
                    <button type="button" class="dia" [class.fora]="!d.doMes" [class.hoje]="d.iso === hoje" [class.sel]="d.iso === valor()"
                      [attr.tabindex]="d.iso === foco() ? 0 : -1" [attr.aria-label]="d.rotulo" [attr.aria-pressed]="d.iso === valor()"
                      [attr.aria-current]="d.iso === hoje ? 'date' : null" [attr.data-iso]="d.iso" [disabled]="d.bloqueado" (click)="escolher(d.iso)">{{ d.n }}</button>
                  </td>
                }
              </tr>
            }
          </tbody>
        </table>
        <div class="pe">
          <button type="button" class="btn xs ghost" (click)="escolher('')">Limpar</button>
          <button type="button" class="btn xs soft" [disabled]="!!max() && hoje > max()!" (click)="escolher(hoje)">Hoje</button>
        </div>
      </div>
    }
  `,
  styles: `
    :host { display: block; min-width: 0; }
    .campo { padding-right: 4px; gap: 8px; }
    :host(.white) .campo { background: var(--surface); }
    .campo.aberto { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-ring); }
    input { border: 0; outline: 0; background: transparent; font: inherit; color: inherit; width: 96px; min-width: 0; flex: 1; }
    .abrir { width: 34px; height: 34px; flex: none; border: 0; border-radius: var(--r); background: transparent; color: var(--muted); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
    .abrir:hover { background: var(--field); color: var(--ink); }
    .cal {
      position: fixed; z-index: 70; width: 288px; padding: 12px;
      background: var(--surface); border: 1px solid var(--line); border-top: 3px solid var(--ink);
      border-radius: var(--r-card); box-shadow: var(--shadow);
    }
    .cab { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }
    .mes { font-family: var(--font-display); font-weight: 500; font-size: 17px; letter-spacing: -0.01em; }
    table { width: 100%; border-collapse: collapse; }
    th { font-size: 12px; font-weight: 600; color: var(--muted); padding: 4px 0; }
    abbr { text-decoration: none; }
    td { padding: 1px; text-align: center; }
    .dia {
      width: 36px; height: 34px; border: 1px solid transparent; border-radius: var(--r); background: transparent;
      font: inherit; font-size: 14px; color: var(--ink); cursor: pointer; font-variant-numeric: tabular-nums;
    }
    .dia:hover { background: var(--field); border-color: var(--line); }
    .dia.fora { color: var(--muted); opacity: .6; }
    .dia.hoje { border-color: var(--accent); color: var(--accent); font-weight: 600; }
    .dia:disabled { color: var(--line-strong); cursor: not-allowed; background: transparent; border-color: transparent; text-decoration: line-through; }
    .dia.sel { background: var(--accent); border-color: var(--accent); color: var(--surface); font-weight: 600; }
    .pe { display: flex; justify-content: space-between; border-top: 1px solid var(--line); margin-top: 8px; padding-top: 8px; }
  `,
})
export class Data {
  readonly valor = model<string>('');
  readonly prefixo = input('');
  readonly rotulo = input('');
  readonly idCampo = input<string>();
  readonly desativado = input(false);
  /** Data máxima ("aaaa-mm-dd"): dias depois dela ficam bloqueados. */
  readonly max = input<string>();

  protected readonly semana = SEMANA;
  protected readonly hoje = iso(new Date());
  protected readonly aberto = signal(false);
  protected readonly pos = signal({ top: null as number | null, bottom: null as number | null, left: 0 });
  /** O que está escrito na caixa; volta a seguir o valor sempre que ele muda. */
  protected readonly digitado = linkedSignal(() => paraTexto(this.valor()));
  /** Dia com o foco no calendário ("aaaa-mm-dd"); o mês mostrado é o dele. */
  protected readonly foco = signal(this.hoje);

  private readonly texto = viewChild.required<ElementRef<HTMLInputElement>>('texto');
  private readonly botao = viewChild.required<ElementRef<HTMLButtonElement>>('botao');
  private readonly painel = viewChild<ElementRef<HTMLDivElement>>('painel');

  protected readonly tituloMes = computed(() => {
    const d = deIso(this.foco())!;
    const mes = MESES[d.getMonth()];
    return `${mes[0].toUpperCase()}${mes.slice(1)} de ${d.getFullYear()}`;
  });

  /** 6 semanas a partir do domingo antes do dia 1. */
  protected readonly grade = computed(() => {
    const f = deIso(this.foco())!;
    const inicio = new Date(f.getFullYear(), f.getMonth(), 1 - new Date(f.getFullYear(), f.getMonth(), 1).getDay());
    return Array.from({ length: 6 }, (_, s) =>
      Array.from({ length: 7 }, (_, k) => {
        const d = new Date(inicio.getFullYear(), inicio.getMonth(), inicio.getDate() + s * 7 + k);
        return {
          iso: iso(d), n: d.getDate(), doMes: d.getMonth() === f.getMonth(), bloqueado: !!this.max() && iso(d) > this.max()!,
          rotulo: `${SEMANA[d.getDay()][1]}, ${d.getDate()} de ${MESES[d.getMonth()]} de ${d.getFullYear()}`,
        };
      }),
    );
  });

  /** Põe as barras sozinho; com 8 números válidos, já vale como data. Vazio limpa. */
  digitar(campo: HTMLInputElement): void {
    const n = campo.value.replace(/\D/g, '').slice(0, 8);
    const t = [n.slice(0, 2), n.slice(2, 4), n.slice(4)].filter(Boolean).join('/');
    campo.value = t;
    this.digitado.set(t);
    if (!n) return this.valor.set('');
    if (n.length === 8) {
      const d = new Date(+n.slice(4), +n.slice(2, 4) - 1, +n.slice(0, 2));
      const ok = d.getDate() === +n.slice(0, 2) && d.getMonth() === +n.slice(2, 4) - 1 && !(this.max() && iso(d) > this.max()!);
      if (ok) this.valor.set(iso(d));
    }
  }

  /** Saiu com data incompleta ou impossível: volta a mostrar a data que vale. */
  sairDoTexto(): void {
    this.digitado.set(paraTexto(this.valor()));
  }

  abrir(): void {
    const r = this.texto().nativeElement.closest('.campo')!.getBoundingClientRect();
    const altura = 340;
    const paraCima = window.innerHeight - r.bottom < altura + 8 && r.top > window.innerHeight - r.bottom;
    const left = Math.min(r.left, window.innerWidth - 296);
    this.pos.set({ top: paraCima ? null : r.bottom + 4, bottom: paraCima ? window.innerHeight - r.top + 4 : null, left });
    this.foco.set(this.valor() || this.hoje);
    this.aberto.set(true);
    setTimeout(() => this.focarDia());
  }

  fechar(devolverFoco: boolean): void {
    if (!this.aberto()) return;
    this.aberto.set(false);
    if (devolverFoco) this.botao().nativeElement.focus();
  }

  escolher(v: string): void {
    this.valor.set(v);
    this.digitado.set(paraTexto(v));
    this.fechar(true);
  }

  mudarMes(n: number): void {
    const f = deIso(this.foco())!;
    const ultimo = new Date(f.getFullYear(), f.getMonth() + n + 1, 0).getDate();
    this.foco.set(iso(new Date(f.getFullYear(), f.getMonth() + n, Math.min(f.getDate(), ultimo))));
  }

  tecla(e: KeyboardEvent): void {
    const naGrade = (e.target as HTMLElement).classList.contains('dia');
    const andar = (dias: number) => {
      e.preventDefault();
      const f = deIso(this.foco())!;
      this.foco.set(iso(new Date(f.getFullYear(), f.getMonth(), f.getDate() + dias)));
      setTimeout(() => this.focarDia());
    };
    if (e.key === 'Escape') { e.preventDefault(); return this.fechar(true); }
    if (!naGrade) return;
    switch (e.key) {
      case 'ArrowLeft': return andar(-1);
      case 'ArrowRight': return andar(1);
      case 'ArrowUp': return andar(-7);
      case 'ArrowDown': return andar(7);
      case 'Home': return andar(-deIso(this.foco())!.getDay());
      case 'End': return andar(6 - deIso(this.foco())!.getDay());
      case 'PageUp': case 'PageDown':
        e.preventDefault();
        this.mudarMes(e.key === 'PageUp' ? -1 : 1);
        setTimeout(() => this.focarDia());
    }
  }

  cliqueFora(e: PointerEvent): void {
    if (!this.aberto()) return;
    const alvo = e.target as Node;
    if (this.botao().nativeElement.contains(alvo) || this.painel()?.nativeElement.contains(alvo)) return;
    this.fechar(false);
  }

  aoRolar(e: Event): void {
    if (this.aberto() && !this.painel()?.nativeElement.contains(e.target as Node)) this.fechar(false);
  }

  private focarDia(): void {
    this.painel()?.nativeElement.querySelector<HTMLButtonElement>(`[data-iso="${this.foco()}"]`)?.focus();
  }
}
