import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { ProdutosService, hojeArquivo, salvarArquivo } from '../../core/produtos';
import { EstoqueService, Movimento, NOME_MOVIMENTO, Sentido } from '../../core/vendas';
import { Data } from '../../shared/data';
import { Icon } from '../../shared/icon';
import { Total } from '../../shared/total';
import { hojeIso, somarDias } from '../financeiro/contas';

/** Atalhos de período: rótulo e quantos dias para trás (null = desde o começo). */
const PERIODOS: { nome: string; dias: number | null }[] = [
  { nome: 'Tudo', dias: null },
  { nome: 'Hoje', dias: 0 },
  { nome: '7 dias', dias: 7 },
  { nome: '30 dias', dias: 30 },
  { nome: '90 dias', dias: 90 },
  { nome: '12 meses', dias: 365 },
];

/** Entradas e saídas de um produto, com data e hora. Abre pelo botão do detalhe do produto (P2). */
@Component({
  selector: 'app-entradas-saidas',
  imports: [RouterLink, Icon, DatePipe, Data, Total],
  template: `
<div class="page">
  <div class="page-head">
    <div class="grow">
      <h1>Entradas e saídas</h1>
      @if (dadosProduto(); as p) { <p><span class="strong">{{ p.nome }}</span> · {{ p.categoria.nome }}</p> }
    </div>
    <a class="btn" [routerLink]="['/produtos', id()]"><app-icon name="arrow-left" />Voltar ao produto</a>
    <button class="btn" type="button" [disabled]="exportando() || !lista()?.total" (click)="exportar()"><app-icon name="download" />{{ exportando() ? 'Gerando…' : 'Exportar planilha' }}</button>
  </div>

  @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }

  @let t = dadosTotais();
  <div class="totals">
    <div appTotal rotulo="Saldo atual" icone="package" [valor]="dadosProduto() ? textoDecimal(dadosProduto()!.estoque_atual) + un() : null"></div>
    <button type="button" appTotal rotulo="Entradas no período" icone="arrow-down" tom="ok" [valor]="t ? textoDecimal(t.entradas) + un() : null"
      [legenda]="vezes(t?.qtd_entradas, 'entrada', 'entradas')" [ativo]="sentido() === 'ENTRADA'" (click)="usarTotal('ENTRADA')"></button>
    <button type="button" appTotal rotulo="Saídas no período" icone="arrow-up" tom="red" [valor]="t ? textoDecimal(t.saidas) + un() : null"
      [legenda]="vezes(t?.qtd_saidas, 'saída', 'saídas')" [ativo]="sentido() === 'SAIDA'" (click)="usarTotal('SAIDA')"></button>
  </div>

  <div class="card">
    <div class="row" style="flex-wrap:wrap">
      <div class="chips" role="group" aria-label="Período">
        @for (p of periodos; track p.nome) {
          <button type="button" class="chip" [class.on]="periodo() === p" [attr.aria-pressed]="periodo() === p" (click)="usarPeriodo(p.dias)">{{ p.nome }}</button>
        }
      </div>
      <app-data class="white" prefixo="De" [valor]="de()" (valorChange)="mudar(de, $event)" />
      <app-data class="white" prefixo="Até" [valor]="ate()" (valorChange)="mudar(ate, $event)" />
      <div class="chips" role="group" aria-label="Entradas ou saídas">
        @for (s of sentidos; track s.valor) {
          <button type="button" class="chip" [class.on]="sentido() === s.valor" [attr.aria-pressed]="sentido() === s.valor" (click)="mudar(sentido, s.valor)">{{ s.nome }}</button>
        }
      </div>
    </div>

    <table class="table" [attr.aria-busy]="movs.isLoading()">
      <thead><tr><th>Data e hora</th><th>Tipo</th><th class="r">Quantidade</th><th class="r">Saldo após</th><th>Origem</th><th>Feito por</th><th>Observação</th></tr></thead>
      <tbody>
        @for (m of lista()?.itens ?? []; track m.id) {
          <tr>
            <td class="nowrap">{{ m.em | date: 'dd/MM/yyyy' }} <span class="mut">às {{ m.em | date: 'HH:mm' }}</span></td>
            <td>{{ nome[m.tipo] }}</td>
            <td class="r strong nowrap" [class.ok]="m.quantidade > 0" [class.red]="m.quantidade < 0">{{ m.quantidade > 0 ? '+' : '−' }}{{ textoDecimal(abs(m.quantidade)) }}</td>
            <td class="r">{{ textoDecimal(m.saldo_apos) }}</td>
            <td>@if (m.nota_id) { <a class="acc" [routerLink]="['/notas', m.nota_id]">NF-e {{ m.nota_numero }}</a> }
              @else if (m.venda_id) { Venda nº {{ m.venda_id }} }
              @else { — }</td>
            <td>{{ m.usuario_nome ?? '—' }}</td>
            <td class="mut">{{ observacao(m) }}</td>
          </tr>
        } @empty {
          <tr><td colspan="7" class="mut">{{ movs.isLoading() ? 'Carregando…' : temFiltro() ? 'Nenhuma entrada ou saída com esses filtros.' : 'Este produto ainda não teve entrada nem saída.' }}</td></tr>
        }
      </tbody>
    </table>
    <div class="pager">
      <span>{{ vezes(lista()?.total ?? 0, 'movimentação', 'movimentações') }}</span>
      <div class="pages">
        <button type="button" aria-label="Página anterior" (click)="pagina.set(pagina() - 1)" [disabled]="pagina() === 1"><app-icon name="chevron-left" [size]="16" /></button>
        <span>Página {{ pagina() }} de {{ totalPaginas() }}</span>
        <button type="button" aria-label="Próxima página" (click)="pagina.set(pagina() + 1)" [disabled]="pagina() >= totalPaginas()"><app-icon name="chevron-right" [size]="16" /></button>
      </div>
    </div>
  </div>
</div>`,
})
export class EntradasSaidas {
  private readonly api = inject(EstoqueService);
  private readonly produtos = inject(ProdutosService);
  protected readonly nome = NOME_MOVIMENTO;
  protected readonly abs = Math.abs;
  protected readonly textoDecimal = textoDecimal;
  protected readonly periodos = PERIODOS;
  protected readonly sentidos: { valor: Sentido | ''; nome: string }[] = [
    { valor: '', nome: 'Entradas e saídas' },
    { valor: 'ENTRADA', nome: 'Só entradas' },
    { valor: 'SAIDA', nome: 'Só saídas' },
  ];
  private readonly porPagina = 30;

  readonly id = input.required<string>();
  readonly de = signal('');
  readonly ate = signal('');
  readonly sentido = signal<Sentido | ''>('');
  readonly pagina = signal(1);
  readonly exportando = signal(false);
  readonly erroExportar = signal<string | null>(null);

  private readonly filtro = computed(() => ({
    produto_id: Number(this.id()), de: this.de(), ate: this.ate(), sentido: this.sentido() || undefined,
  }));

  readonly produto = rxResource({ params: () => Number(this.id()), stream: ({ params }) => this.produtos.detalhe(params) });
  readonly movs = rxResource({
    params: () => ({ ...this.filtro(), pagina: this.pagina(), por_pagina: this.porPagina }),
    stream: ({ params }) => this.api.movimentacoes(params),
  });
  readonly totais = rxResource({
    params: () => ({ produto_id: Number(this.id()), de: this.de(), ate: this.ate() }),
    stream: ({ params }) => this.api.totais(params),
  });

  // value() lança erro quando a chamada falha; assim a tela continua de pé e mostra a mensagem.
  readonly dadosProduto = computed(() => (this.produto.hasValue() ? this.produto.value() : undefined));
  readonly dadosTotais = computed(() => (this.totais.hasValue() ? this.totais.value() : undefined));
  readonly lista = computed(() => (this.movs.hasValue() ? this.movs.value() : undefined));

  readonly totalPaginas = computed(() => Math.max(1, Math.ceil((this.lista()?.total ?? 0) / this.porPagina)));
  readonly temFiltro = computed(() => !!this.de() || !!this.ate() || !!this.sentido());
  readonly un = computed(() => (this.dadosProduto() ? ' ' + this.dadosProduto()!.unidade_venda : ''));
  readonly erro = computed(() => {
    const e = this.produto.error() ?? this.movs.error() ?? this.totais.error();
    return e ? mensagemDeErro(e) : this.erroExportar();
  });
  /** Atalho ligado: o que dá exatamente as datas de agora. */
  readonly periodo = computed(() => (this.ate() ? null : PERIODOS.find((p) => this.inicio(p.dias) === this.de()) ?? null));

  private inicio(dias: number | null): string {
    return dias === null ? '' : somarDias(hojeIso(), -dias);
  }

  usarPeriodo(dias: number | null): void {
    this.de.set(this.inicio(dias));
    this.mudar(this.ate, '');
  }

  /** Total do topo: mostra só aquele lado; clicar de novo volta a mostrar os dois. */
  usarTotal(s: Sentido): void {
    this.mudar(this.sentido, this.sentido() === s ? '' : s);
  }

  mudar<T>(s: { set(v: T): void }, v: T): void {
    s.set(v);
    this.pagina.set(1);
  }

  exportar(): void {
    this.exportando.set(true);
    this.erroExportar.set(null);
    this.api.exportarMovimentacoes(this.filtro()).subscribe({
      next: (blob) => { salvarArquivo(blob, `entradas-e-saidas-${hojeArquivo()}.csv`); this.exportando.set(false); },
      error: (e) => { this.erroExportar.set(mensagemDeErro(e)); this.exportando.set(false); },
    });
  }

  vezes(n: number | undefined, um: string, varios: string): string {
    return n === undefined ? '' : `${n} ${n === 1 ? um : varios}`;
  }

  observacao(m: Movimento): string {
    return [m.motivo, m.observacao].filter((x) => !!x).join(' · ') || '—';
  }
}
