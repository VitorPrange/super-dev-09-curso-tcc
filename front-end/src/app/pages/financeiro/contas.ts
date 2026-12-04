import { DatePipe } from '@angular/common';
import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { Conta, FORMAS_CONTA, FiltroSituacao, FinanceiroService, FornecedoresService } from '../../core/financeiro';
import { numeroNota, paraCentavos } from '../../core/notas';
import { FormaPagamento, NOME_FORMA } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { Escolha, Opcao } from '../../shared/escolha';
import { Data } from '../../shared/data';
import { Total } from '../../shared/total';
import { AbasFinanceiro } from './abas';

/** Data de hoje no formato do <input type="date"> (fuso local). */
export function hojeIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** Soma dias a uma data "aaaa-mm-dd". */
export function somarDias(iso: string, dias: number): string {
  const [a, m, d] = iso.split('-').map(Number);
  const x = new Date(a, m - 1, d + dias);
  return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`;
}

type Atalho = 'hoje' | 'proximos7' | 'atrasadas';

/** O filtro que mostra exatamente cada total do topo (mesmas regras do resumo no back-end). */
function atalho(a: Atalho, hoje: string): { situacao: FiltroSituacao; de: string; ate: string } {
  if (a === 'atrasadas') return { situacao: 'ATRASADAS', de: '', ate: '' };
  if (a === 'hoje') return { situacao: 'ABERTAS', de: hoje, ate: hoje };
  return { situacao: 'ABERTAS', de: somarDias(hoje, 1), ate: somarDias(hoje, 7) };
}

/** Centavos → "1.240,00" para preencher um campo de valor. */
export function valorCampo(centavos: number): string {
  return (centavos / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/**
 * F1 — Contas a pagar, com F2 (registrar pagamento). Só as parcelas das notas: o financeiro do PAM não tem conta lançada à mão.
 * `?conta=<id>` abre direto o pagamento daquela conta (link do Início e do fornecedor).
 * `?ver=atrasadas|7dias|3dias` chega já filtrada (totais do Início e avisos do sino).
 */
@Component({
  selector: 'app-contas',
  imports: [RouterLink, Icon, DatePipe, AbasFinanceiro, Total, Escolha, Opcao, Data],
  templateUrl: './contas.html',
  styles: `.link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }`,
})
export class Contas {
  private readonly api = inject(FinanceiroService);
  private readonly fornecedoresApi = inject(FornecedoresService);
  protected readonly reais = reais;
  protected readonly numeroNota = numeroNota;
  protected readonly formas = FORMAS_CONTA;
  protected readonly nomeForma = NOME_FORMA;
  protected readonly porPagina = 50;

  /** Rota fixa antiga (`/financeiro/contas/pagar`); não usada. */
  readonly estado = input<string>();
  readonly conta = input<string>();
  readonly ver = input<string>();

  readonly situacao = signal<FiltroSituacao>('ABERTAS');
  readonly fornecedor = signal<number | null>(null);
  readonly de = signal('');
  readonly ate = signal('');
  readonly busca = signal('');
  readonly pagina = signal(1);

  readonly lista = rxResource({
    params: () => ({
      situacao: this.situacao(), fornecedor_id: this.fornecedor(), de: this.de(), ate: this.ate(),
      q: this.busca().trim(), pagina: this.pagina(), por_pagina: this.porPagina,
    }),
    stream: ({ params }) => this.api.contas(params),
  });
  readonly resumo = rxResource({ stream: () => this.api.resumo() });
  readonly fornecedores = rxResource({ stream: () => this.fornecedoresApi.listar('') });
  readonly totalPaginas = computed(() => Math.max(1, Math.ceil((this.lista.value()?.total ?? 0) / this.porPagina)));

  // --- modais ---
  readonly pagando = signal<Conta | null>(null);
  readonly reabrindo = signal<Conta | null>(null);
  readonly erro = signal<string | null>(null);
  readonly enviando = signal(false);
  readonly aviso = signal<string | null>(null);

  readonly dataPg = signal('');
  readonly valorPg = signal('');
  readonly formaPg = signal<FormaPagamento>('PIX');
  readonly obsPg = signal('');
  readonly quitarPg = signal(false);
  /** Valor digitado menor do que falta: pergunta se é só uma parte ou se quita com desconto. */
  readonly menorQueFalta = computed(() => {
    const c = this.pagando();
    const v = paraCentavos(this.valorPg());
    return !!c && !!v && v > 0 && v < c.falta;
  });


  protected readonly hoje = hojeIso();

  /** Qual total do topo está ligado (o filtro de agora é exatamente o dele). */
  readonly totalAtivo = computed<Atalho | null>(() => {
    for (const a of ['hoje', 'proximos7', 'atrasadas'] as Atalho[]) {
      const f = atalho(a, this.hoje);
      if (this.situacao() === f.situacao && this.de() === f.de && this.ate() === f.ate && !this.fornecedor() && !this.busca().trim()) return a;
    }
    return null;
  });

  constructor() {
    // ?ver=…: chega filtrada.
    effect(() => {
      const v = this.ver();
      if (v === 'atrasadas') untracked(() => this.aplicar(atalho('atrasadas', this.hoje)));
      else if (v === '7dias' || v === '3dias') {
        untracked(() => this.aplicar({ situacao: 'ABERTAS', de: this.hoje, ate: somarDias(this.hoje, v === '7dias' ? 7 : 3) }));
      }
    });
    // ?conta=<id>: abre o pagamento quando a lista chegar (uma vez).
    let aberto = false;
    effect(() => {
      const id = Number(this.conta());
      const itens = this.lista.value()?.itens;
      if (aberto || !id || !itens) return;
      const c = itens.find((x) => x.id === id);
      if (c && c.situacao !== 'PAGA') {
        aberto = true;
        untracked(() => this.abrirPagamento(c));
      }
    });
  }

  /** Clique num total do topo: liga o filtro dele; clicar de novo volta para "em aberto". */
  usarTotal(a: Atalho): void {
    this.fornecedor.set(null);
    this.busca.set('');
    this.aplicar(this.totalAtivo() === a ? { situacao: 'ABERTAS', de: '', ate: '' } : atalho(a, this.hoje));
  }

  private aplicar(f: { situacao: FiltroSituacao; de: string; ate: string }): void {
    this.situacao.set(f.situacao);
    this.de.set(f.de);
    this.ate.set(f.ate);
    this.pagina.set(1);
  }

  filtrar<T>(sinal: { set(v: T): void }, valor: T): void {
    sinal.set(valor);
    this.pagina.set(1);
  }

  irPara(p: number): void {
    this.pagina.set(Math.min(Math.max(1, p), this.totalPaginas()));
  }

  origemTexto(c: Conta): string {
    if (c.manual) return c.descricao ?? 'Conta manual';
    return `NF ${numeroNota(c.nota_numero)}${c.parcela_de ? ' · ' + c.parcela_de : ''}`;
  }

  abrirPagamento(c: Conta): void {
    this.erro.set(null);
    this.dataPg.set(this.hoje);
    this.valorPg.set(valorCampo(c.falta));
    this.quitarPg.set(false);
    this.formaPg.set('PIX');
    this.obsPg.set('');
    this.pagando.set(c);
  }

  pagar(c: Conta): void {
    const valor = paraCentavos(this.valorPg());
    if (!valor || valor <= 0) {
      this.erro.set('Informe o valor pago.');
      return;
    }
    this.enviando.set(true);
    this.erro.set(null);
    this.api.pagar(c.id, { data: this.dataPg() || null, valor_pago: valor, forma_pagamento: this.formaPg(), observacao: this.obsPg().trim() || null, quitar: !this.menorQueFalta() || this.quitarPg() }).subscribe({
      next: (conta) => this.depois(conta.situacao === 'PAGA'
        ? `Pagamento de ${reais(valor)} registrado. A saída já está no fluxo de caixa.`
        : `Parte de ${reais(valor)} paga. Falta ${reais(conta.falta)} nesta conta.`),
      error: (e) => this.falhou(e),
    });
  }

  reabrir(c: Conta, motivo: string): void {
    this.enviando.set(true);
    this.api.reabrir(c.id, motivo.trim() || null).subscribe({
      next: () => this.depois('Pagamentos desfeitos. A conta voltou para "Em aberto" e as saídas ganharam estorno no financeiro.'),
      error: (e) => this.falhou(e),
    });
  }

  fechar(): void {
    this.pagando.set(null);
    this.reabrindo.set(null);
  }

  private depois(aviso: string): void {
    this.enviando.set(false);
    this.fechar();
    this.aviso.set(aviso);
    this.lista.reload();
    this.resumo.reload();
  }

  private falhou(e: unknown): void {
    this.enviando.set(false);
    this.erro.set(mensagemDeErro(e));
  }
}
