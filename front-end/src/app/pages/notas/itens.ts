import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { Observable } from 'rxjs';
import { mensagemDeErro, reais } from '../../core/api';
import { campoReais, textoDecimal } from '../../core/mascaras';
import { EstadoItem, ItemAnalise, RevisaoService, arredondar, numeroNota, paraCentavos } from '../../core/notas';
import { PrecosService } from '../../core/produtos';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { Escolha, Opcao } from '../../shared/escolha';
import { Steps } from '../../shared/steps';

type Modal = { tipo: 'preco' | 'margem' | 'travar'; item: ItemAnalise } | null;

const NOME_ESTADO: Record<EstadoItem, string> = {
  NOVO: 'Novo',
  TRAVADO: 'Preço travado',
  SEM_MUDANCA: 'Sem mudança',
  AUMENTO: 'Preço alterado',
  REDUCAO: 'Redução',
};

/** Etapa 2 — Entenda os itens da nota (dados da API), com o menu ⋯ (N8) e os itens ocultos (N11). */
@Component({
  selector: 'app-nota-itens',
  imports: [RouterLink, Icon, Steps, DatePipe, Escolha, Opcao, CampoMascara],
  templateUrl: './itens.html',
  styles: `.menu-pop { right: 8px; top: 40px; width: 300px; text-align: left; z-index: 5; } .menu-pop.up { top: auto; bottom: 40px; } .sub { padding-left: 34px; } .sub .item { padding: 6px 10px; } .popover button.item { width: 100%; background: none; border: 0; font: inherit; text-align: left; cursor: pointer; } .link { background: none; border: 0; padding: 0; font: inherit; cursor: pointer; text-decoration: underline; } .lateral { position: fixed; right: 0; top: 0; bottom: 0; width: min(640px, 100%); background: var(--surface); box-shadow: -8px 0 24px rgba(0,0,0,.12); padding: 24px; overflow: auto; z-index: 20; display: flex; flex-direction: column; gap: 16px; }`,
})
export class NotaItens {
  private readonly api = inject(RevisaoService);
  private readonly precos = inject(PrecosService);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;
  protected readonly numeroNota = numeroNota;
  protected readonly nomeEstado = NOME_ESTADO;
  protected readonly finais = [99, 90, 50, 0];
  protected readonly estados: EstadoItem[] = ['NOVO', 'AUMENTO', 'REDUCAO', 'SEM_MUDANCA', 'TRAVADO'];

  readonly id = input.required<string>();
  readonly estado = input<string>();
  private readonly notaId = computed(() => Number(this.id()));

  readonly nota = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.api.nota(params) });
  readonly analise = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.api.analise(params) });
  readonly erro = signal<string | null>(null);
  readonly erroCarga = computed(() => (this.analise.error() ? mensagemDeErro(this.analise.error()) : null));

  readonly busca = signal('');
  readonly filtroEstado = signal<EstadoItem | ''>('');
  readonly menu = signal<number | null>(null);
  readonly modal = signal<Modal>(null);
  readonly ocultosAbertos = signal(false);
  readonly salvando = signal(false);
  readonly campo = signal('');

  readonly itens = computed(() => {
    const termo = this.busca().trim().toLowerCase();
    const estado = this.filtroEstado();
    return (this.analise.value()?.itens ?? []).filter(
      (i) =>
        (!estado || i.estado === estado) &&
        (!termo || i.x_prod.toLowerCase().includes(termo) || (i.produto?.nome.toLowerCase().includes(termo) ?? false)),
    );
  });

  readonly margemTexto = computed(() => {
    const a = this.analise.value();
    if (!a) return '';
    const m = a.margem_nota ?? a.margem_global;
    const fator = (1 + m / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2 });
    return `Margem sobre custo: ${textoDecimal(m)}%${a.margem_nota !== null ? ' (só desta nota)' : ''} · Preço = custo × ${fator} · Arredondamento ${a.arredondar_precos ? 'ligado' : 'desligado'}`;
  });

  /** Prévia da janela "Margem individual": custo × (1 + Y/100), com arredondamento se ligado. */
  readonly previaMargem = computed(() => {
    const m = this.modal();
    const pct = Number(this.campo().replace(',', '.'));
    if (!m || m.tipo !== 'margem' || isNaN(pct) || pct < 0) return null;
    const calculado = Math.round(m.item.custo_unitario * (1 + pct / 100) * 100);
    const final = this.analise.value()?.arredondar_precos ? arredondar(calculado) : calculado;
    return { calculado, final, fator: (1 + pct / 100).toLocaleString('pt-BR', { maximumFractionDigits: 4 }) };
  });

  readonly precoDigitado = computed(() => paraCentavos(this.campo()));

  protected readonly abs = Math.abs;

  /** (preço − custo) / custo, em %, com uma casa. */
  margemEfetiva(i: ItemAnalise, preco: number): string {
    const custo = i.custo_unitario * 100;
    return (((preco - custo) / custo) * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 });
  }

  classe(e: EstadoItem): string {
    return { NOVO: '', TRAVADO: 'neu', SEM_MUDANCA: 'neu', AUMENTO: 'amb', REDUCAO: 'red' }[e];
  }

  terminarEmPreview(i: ItemAnalise, final: number): number {
    // Igual ao back-end: o primeiro preço igual ou acima do calculado com esses centavos (nunca baixa).
    const c = i.preco_calculado ?? 0;
    const r = c - (c % 100) + final;
    return r >= c ? r : r + 100;
  }

  abrir(tipo: 'preco' | 'margem' | 'travar', item: ItemAnalise): void {
    this.menu.set(null);
    this.erro.set(null);
    if (tipo === 'preco') this.campo.set(campoReais(item.preco_proposto ?? item.produto?.preco_atual ?? 0));
    if (tipo === 'margem') this.campo.set(textoDecimal(item.produto?.margem_individual ?? this.analise.value()?.margem_global ?? 30));
    this.modal.set({ tipo, item });
  }
  fechar(): void {
    this.modal.set(null);
  }

  private executar(obs: Observable<unknown>, depois?: () => void): void {
    this.salvando.set(true);
    this.erro.set(null);
    obs.subscribe({
      next: () => {
        this.salvando.set(false);
        this.modal.set(null);
        this.menu.set(null);
        depois?.();
        this.analise.reload();
      },
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  terminarEm(i: ItemAnalise, final: number): void {
    this.executar(this.api.preco(this.notaId(), i.item_id, { acao: 'TERMINAR_EM', final }));
  }
  restaurar(i: ItemAnalise): void {
    this.executar(this.api.preco(this.notaId(), i.item_id, { acao: 'RESTAURAR' }));
  }
  salvarPreco(i: ItemAnalise): void {
    const preco = this.precoDigitado();
    if (!preco || preco <= 0) {
      this.erro.set('Digite um preço maior que zero.');
      return;
    }
    this.executar(this.api.preco(this.notaId(), i.item_id, { acao: 'MANUAL', preco }));
  }
  salvarMargem(i: ItemAnalise): void {
    const pct = Number(this.campo().replace(',', '.'));
    if (!i.produto || isNaN(pct) || pct < 0) {
      this.erro.set('Digite um percentual maior ou igual a zero.');
      return;
    }
    this.executar(this.precos.definirMargem(i.produto.id, pct, i.produto.margem_individual !== null));
  }
  removerMargem(i: ItemAnalise): void {
    if (i.produto) this.executar(this.precos.removerMargem(i.produto.id));
  }
  travar(i: ItemAnalise): void {
    if (i.produto) this.executar(this.precos.travar(i.produto.id));
  }
  destravar(i: ItemAnalise): void {
    if (i.produto) this.executar(this.precos.destravar(i.produto.id));
  }
  naoRestrito(i: ItemAnalise): void {
    this.executar(this.api.naoRestrito(this.notaId(), i.item_id));
  }
}
