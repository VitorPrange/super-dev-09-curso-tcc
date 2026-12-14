import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, linkedSignal, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { hojeArquivo, salvarArquivo } from '../../core/produtos';
import { EstoqueService, Movimento, NOME_MOVIMENTO, TipoMovimento } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { Escolha, Opcao } from '../../shared/escolha';
import { Data } from '../../shared/data';
import { AbasEstoque } from './abas';

const COR: Record<TipoMovimento, string> = {
  ENTRADA_NOTA: '', SAIDA_VENDA: 'neu', SAIDA_MANUAL: 'neu', AJUSTE: 'amb', PERDA: 'red', SALDO_INICIAL: 'blu', ESTORNO: 'blu',
};

/** P4 — Movimentações de estoque. Nunca são editadas nem apagadas. */
@Component({
  selector: 'app-movimentacoes',
  imports: [RouterLink, Icon, DatePipe, AbasEstoque, Escolha, Opcao, Data],
  template: `
<div class="page">
  <div class="page-head">
    <div class="grow"><h1>Movimentações de estoque</h1><p>Toda entrada e saída, com a origem. Erros se corrigem com ajuste ou estorno.</p></div>
    <button class="btn" type="button" [disabled]="exportando()" (click)="exportar()"><app-icon name="download" />{{ exportando() ? 'Gerando…' : 'Exportar planilha' }}</button>
  </div>
  <app-abas-estoque atual="mov" />
  @if (erroExportar(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
  <div class="card">
    <div class="row" style="flex-wrap:wrap">
      <app-data class="white" prefixo="De" [valor]="de()" (valorChange)="mudar(de, $event)" />
      <app-data class="white" prefixo="Até" [valor]="ate()" (valorChange)="mudar(ate, $event)" />
      <label class="input white search"><app-icon name="search" class="mut" /><span class="sr-only">Filtrar por produto</span>
        <input placeholder="Filtrar por produto" [value]="busca()" (input)="mudar(busca, $any($event.target).value)" /></label>
      <app-escolha class="white" rotulo="Tipo" [valor]="tipo()" (valorChange)="mudar(tipo, $any($event))">
        <app-opcao valor="" rotulo="Tipo: todos" />
        @for (t of tipos; track t) { <app-opcao [valor]="t" [rotulo]="nome[t]" /> }
      </app-escolha>
      @if (produto_id()) { <a class="btn sm" routerLink="/estoque/movimentacoes">Todos os produtos</a> }
    </div>
    <table class="table">
      <thead><tr><th>Data</th><th>Produto</th><th>Tipo</th><th class="r">Qtd.</th><th class="r">Saldo após</th><th>Origem</th><th>Observação</th></tr></thead>
      <tbody>
        @for (m of movs.value()?.itens ?? []; track m.id) {
          <tr>
            <td class="mut">{{ m.em | date: 'dd/MM · HH:mm' }}</td>
            <td class="strong"><a [routerLink]="['/produtos', m.produto_id]">{{ m.produto_nome }}</a></td>
            <td><span class="badge {{ cor[m.tipo] }}">{{ nome[m.tipo] }}</span></td>
            <td class="r strong" [class.ok]="m.quantidade > 0" [class.red]="m.quantidade < 0">{{ m.quantidade > 0 ? '+' : '−' }}{{ textoDecimal(abs(m.quantidade)) }}</td>
            <td class="r">{{ textoDecimal(m.saldo_apos) }}</td>
            <td>@if (m.nota_id) { <a class="acc" [routerLink]="['/notas', m.nota_id]">NF-e {{ m.nota_numero }}</a> }
              @else if (m.venda_id) { <span class="acc">Venda nº {{ m.venda_id }}</span> }
              @else { {{ m.usuario_nome ?? '—' }} }</td>
            <td class="mut">{{ origem(m) }}</td>
          </tr>
        } @empty {
          <tr><td colspan="7" class="mut">{{ movs.isLoading() ? 'Carregando…' : 'Nenhuma movimentação encontrada.' }}</td></tr>
        }
      </tbody>
    </table>
    <div class="pager">
      <span>{{ movs.value()?.total ?? 0 }} movimentações</span>
      <div class="pages">
        <button type="button" aria-label="Página anterior" (click)="pagina.set(pagina() - 1)" [disabled]="pagina() === 1"><app-icon name="chevron-left" [size]="16" /></button>
        <span>Página {{ pagina() }} de {{ totalPaginas() }}</span>
        <button type="button" aria-label="Próxima página" (click)="pagina.set(pagina() + 1)" [disabled]="pagina() >= totalPaginas()"><app-icon name="chevron-right" [size]="16" /></button>
      </div>
    </div>
  </div>
</div>`,
})
export class Movimentacoes {
  private readonly api = inject(EstoqueService);
  protected readonly nome = NOME_MOVIMENTO;
  protected readonly cor = COR;
  protected readonly tipos = Object.keys(NOME_MOVIMENTO) as TipoMovimento[];
  protected readonly abs = Math.abs;
  protected readonly textoDecimal = textoDecimal;
  protected readonly porPagina = 30;

  /** ?produto_id=… vindo do detalhe do produto. */
  readonly produto_id = input<string>();
  /** ?desde=aaaa-mm-dd vindo do total "Saídas nos últimos 30 dias" do produto. */
  readonly desde = input<string>();
  readonly de = linkedSignal(() => this.desde() ?? '');
  readonly ate = signal('');
  readonly busca = signal('');
  readonly tipo = signal('');
  readonly pagina = signal(1);
  readonly exportando = signal(false);
  readonly erroExportar = signal<string | null>(null);

  readonly movs = rxResource({
    params: () => ({
      produto_id: this.produto_id() ? Number(this.produto_id()) : undefined,
      tipo: (this.tipo() || undefined) as TipoMovimento | undefined,
      de: this.de(), ate: this.ate(), q: this.busca().trim(), pagina: this.pagina(), por_pagina: this.porPagina,
    }),
    stream: ({ params }) => this.api.movimentacoes(params),
  });
  readonly totalPaginas = computed(() => Math.max(1, Math.ceil((this.movs.value()?.total ?? 0) / this.porPagina)));

  /** Baixa a lista inteira com os filtros de agora, numa planilha que abre no Excel. */
  exportar(): void {
    this.exportando.set(true);
    this.erroExportar.set(null);
    this.api.exportarMovimentacoes({
      produto_id: this.produto_id() ? Number(this.produto_id()) : undefined,
      tipo: (this.tipo() || undefined) as TipoMovimento | undefined,
      de: this.de(), ate: this.ate(), q: this.busca().trim(),
    }).subscribe({
      next: (blob) => { salvarArquivo(blob, `movimentacoes-${hojeArquivo()}.csv`); this.exportando.set(false); },
      error: (e) => { this.erroExportar.set(mensagemDeErro(e)); this.exportando.set(false); },
    });
  }

  mudar(s: { set(v: string): void }, v: string): void {
    s.set(v);
    this.pagina.set(1);
  }

  origem(m: Movimento): string {
    return [m.motivo, m.observacao].filter((x) => !!x).join(' · ') || '—';
  }
}
