import { DatePipe } from '@angular/common';
import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { Conta, FORMAS_CONTA, FiltroSituacao, FinanceiroService, FornecedoresService } from '../../core/financeiro';
import { numeroNota, paraCentavos } from '../../core/notas';
import { FormaPagamento, NOME_FORMA } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { AbasFinanceiro } from './abas';

/** Data de hoje no formato do <input type="date"> (fuso local). */
export function hojeIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** Centavos → "1.240,00" para preencher um campo de valor. */
export function valorCampo(centavos: number): string {
  return (centavos / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/**
 * F1 — Contas a pagar, com F2 (registrar pagamento) e "Nova conta".
 * `?conta=<id>` abre direto o pagamento daquela conta (link do Início e do fornecedor).
 */
@Component({
  selector: 'app-contas',
  imports: [RouterLink, Icon, DatePipe, AbasFinanceiro],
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

  readonly situacao = signal<FiltroSituacao>('ABERTAS');
  readonly origem = signal<'' | 'NOTA' | 'MANUAL'>('');
  readonly fornecedor = signal<number | null>(null);
  readonly de = signal('');
  readonly ate = signal('');
  readonly busca = signal('');
  readonly pagina = signal(1);

  readonly lista = rxResource({
    params: () => ({
      situacao: this.situacao(), origem: this.origem(), fornecedor_id: this.fornecedor(), de: this.de(), ate: this.ate(),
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
  readonly criando = signal(false);
  readonly erro = signal<string | null>(null);
  readonly enviando = signal(false);
  readonly aviso = signal<string | null>(null);

  readonly dataPg = signal('');
  readonly valorPg = signal('');
  readonly formaPg = signal<FormaPagamento>('PIX');
  readonly obsPg = signal('');

  readonly novaDesc = signal('');
  readonly novaVenc = signal('');
  readonly novaValor = signal('');
  readonly novaForn = signal<number | null>(null);
  readonly novaNumero = signal('');
  readonly novaObs = signal('');

  protected readonly hoje = hojeIso();

  constructor() {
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
    this.valorPg.set(valorCampo(c.valor));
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
    this.api.pagar(c.id, { data: this.dataPg() || null, valor_pago: valor, forma_pagamento: this.formaPg(), observacao: this.obsPg().trim() || null }).subscribe({
      next: () => this.depois(`Pagamento de ${reais(valor)} registrado. A saída já está no fluxo de caixa.`),
      error: (e) => this.falhou(e),
    });
  }

  reabrir(c: Conta, motivo: string): void {
    this.enviando.set(true);
    this.api.reabrir(c.id, motivo.trim() || null).subscribe({
      next: () => this.depois('Conta reaberta. O pagamento ganhou um estorno no financeiro.'),
      error: (e) => this.falhou(e),
    });
  }

  abrirNova(): void {
    this.erro.set(null);
    this.novaDesc.set('');
    this.novaVenc.set(this.hoje);
    this.novaValor.set('');
    this.novaForn.set(null);
    this.novaNumero.set('');
    this.novaObs.set('');
    this.criando.set(true);
  }

  criar(): void {
    const valor = paraCentavos(this.novaValor());
    if (!this.novaDesc().trim() || !this.novaVenc() || !valor || valor <= 0) {
      this.erro.set('Preencha descrição, vencimento e valor.');
      return;
    }
    this.enviando.set(true);
    this.erro.set(null);
    this.api.novaConta({
      descricao: this.novaDesc().trim(), vencimento: this.novaVenc(), valor, fornecedor_id: this.novaForn(),
      numero: this.novaNumero().trim() || null, observacao: this.novaObs().trim() || null,
    }).subscribe({
      next: () => this.depois('Conta criada.'),
      error: (e) => this.falhou(e),
    });
  }

  fechar(): void {
    this.pagando.set(null);
    this.reabrindo.set(null);
    this.criando.set(false);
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
