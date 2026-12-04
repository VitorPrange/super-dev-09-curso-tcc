import { DatePipe } from '@angular/common';
import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { reais } from '../../core/api';
import { FinanceiroService, NOME_ORIGEM } from '../../core/financeiro';
import { Icon } from '../../shared/icon';
import { Escolha, Opcao } from '../../shared/escolha';
import { Data } from '../../shared/data';
import { Total } from '../../shared/total';
import { AbasFinanceiro } from './abas';
import { hojeIso } from './contas';

type Periodo = '7' | '30' | 'mes' | 'custom';

function somarDias(iso: string, dias: number): string {
  const [a, m, d] = iso.split('-').map(Number);
  const dt = new Date(a, m - 1, d + dias);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')}`;
}

/** F3 — Fluxo de caixa: realizado (lançamentos) e previsto (contas em aberto). Gráfico feito só com CSS. */
@Component({
  selector: 'app-fluxo',
  imports: [RouterLink, Icon, DatePipe, AbasFinanceiro, Total, Escolha, Opcao, Data],
  templateUrl: './fluxo.html',
  styles: `
    .chart { display: flex; align-items: flex-end; gap: 4px; height: 220px; padding: 0 8px; border-bottom: 1px solid var(--line); }
    .day { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; gap: 6px; height: 100%; justify-content: flex-end; }
    .bars { display: flex; gap: 2px; align-items: flex-end; height: calc(100% - 22px); width: 100%; justify-content: center; }
    .bar { width: 40%; max-width: 16px; border-radius: 2px 2px 0 0; }
    .in { background: var(--accent); } .out { background: var(--danger); } .prev { background: repeating-linear-gradient(45deg, var(--danger-line), var(--danger-line) 3px, var(--surface) 3px, var(--surface) 7px); border: 1px dashed var(--danger); }
    .lbl { font-size: 11px; color: var(--muted); white-space: nowrap; height: 16px; }
    .legend { display: flex; gap: 18px; font-size: 13px; color: var(--muted); }
    .legend i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; }
  `,
})
export class Fluxo {
  private readonly api = inject(FinanceiroService);
  protected readonly reais = reais;
  protected readonly nomeOrigem = NOME_ORIGEM;
  private readonly hoje = hojeIso();

  readonly periodo = signal<Periodo>('mes');
  readonly de = signal(somarDias(this.hoje, -29));
  readonly ate = signal(this.hoje);
  readonly previsto = signal(true);
  /** "De onde veio": tudo, só vendas ou só contas pagas. */
  readonly grupo = signal<'' | 'VENDAS' | 'CONTAS'>('');
  /** Contas abertas (previstas) não aparecem quando o filtro é "Só vendas". */
  readonly comPrevisto = computed(() => this.previsto() && this.grupo() !== 'VENDAS');

  readonly intervalo = computed<{ de?: string; ate?: string }>(() => {
    switch (this.periodo()) {
      case '7': return { de: somarDias(this.hoje, -6), ate: this.hoje };
      case '30': return { de: somarDias(this.hoje, -29), ate: this.hoje };
      case 'custom': return { de: this.de(), ate: this.ate() };
      default: return {}; // o back usa o mês atual inteiro
    }
  });

  readonly fluxo = rxResource({
    params: () => ({ ...this.intervalo(), previsto: this.comPrevisto(), grupo: this.grupo() || undefined }),
    stream: ({ params }) => this.api.fluxo(params),
  });

  /** Altura das barras em % do maior valor do período. */
  readonly dias = computed(() => {
    const dias = this.fluxo.value()?.dias ?? [];
    const maior = Math.max(1, ...dias.map((d) => Math.max(d.entradas, d.saidas + d.saidas_previstas)));
    const passo = dias.length > 16 ? Math.ceil(dias.length / 10) : 1;
    return dias.map((d, i) => ({
      ...d,
      hEntrada: (d.entradas / maior) * 100,
      hSaida: (d.saidas / maior) * 100,
      hPrevista: (d.saidas_previstas / maior) * 100,
      rotulo: i % passo === 0,
    }));
  });

  /** ?so=contas: chega mostrando só as contas pagas do mês (total "Pagas no mês" de Contas a pagar). */
  readonly so = input<string>();

  constructor() {
    effect(() => {
      if (this.so() === 'contas') untracked(() => { this.periodo.set('mes'); this.grupo.set('CONTAS'); });
    });
  }

  escolher(p: Periodo): void {
    this.periodo.set(p);
  }
}
