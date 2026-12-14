import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { FinanceiroService, Lancamento, NOME_ORIGEM } from '../../core/financeiro';
import { NOME_FORMA } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { Escolha, Opcao } from '../../shared/escolha';
import { AbasFinanceiro } from './abas';

/** Lançamentos: tudo o que entrou (vendas) e saiu (pagamento das contas das notas), com link para a origem.
 * Não há lançamento à mão: o financeiro do Pet Agro é só das notas e das vendas. */
@Component({
  selector: 'app-lancamentos',
  imports: [RouterLink, Icon, DatePipe, AbasFinanceiro, Escolha, Opcao],
  styles: `.link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; } .estornado { text-decoration: line-through; }`,
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Lançamentos</h1><p>Cada entrada e saída de dinheiro, com a origem. Nada se apaga: erros se corrigem com estorno.</p></div></div>
  <app-abas-financeiro atual="lanc" />
    <div class="card">
      <div class="row">
        <label class="input white search grow"><app-icon name="search" class="mut" /><span class="sr-only">Buscar lançamento</span>
          <input placeholder="Buscar por descrição ou categoria" [value]="busca()" (input)="busca.set($any($event.target).value); pagina.set(1)" /></label>
        <app-escolha class="white" rotulo="Tipo" [valor]="filtroTipo()" (valorChange)="filtroTipo.set($any($event)); pagina.set(1)">
          <app-opcao valor="" rotulo="Tipo: todos" />
          <app-opcao valor="RECEITA" rotulo="Receitas" />
          <app-opcao valor="DESPESA" rotulo="Despesas" />
        </app-escolha>
      </div>
      <table class="table">
        <thead><tr><th>Data</th><th>Descrição</th><th>Categoria</th><th>Forma</th><th class="r">Valor</th><th><span class="sr-only">Ações</span></th></tr></thead>
        <tbody>
          @for (l of lista.value()?.itens ?? []; track l.id) {
            <tr [class.muted]="l.travado || l.estornado">
              <td>{{ l.data | date: 'dd/MM' }}</td>
              <td [class.estornado]="l.estornado">
                @if (l.travado) { <app-icon name="lock" [size]="13" /> }
                {{ l.descricao }}
                @if (l.origem !== 'MANUAL') { <span class="badge sm" [class.amb]="l.origem === 'PAGAMENTO'" [class.neu]="l.origem === 'ESTORNO'">{{ nomeOrigem[l.origem] }}</span> }
                @if (l.observacao) { <div class="small mut">{{ l.observacao }}</div> }
              </td>
              <td>{{ l.categoria }}</td>
              <td>{{ l.forma_pagamento ? nomeForma[l.forma_pagamento] : '—' }}</td>
              <td class="r" [class.ok]="l.tipo === 'RECEITA' && !l.travado" [class.red]="l.tipo === 'DESPESA' && !l.travado">{{ l.tipo === 'RECEITA' ? '+' : '−' }} {{ reais(l.valor) }}</td>
              <td>
                @if (l.origem === 'VENDA') { <a class="small acc" routerLink="/venda" [queryParams]="{ vendas: 'hoje' }">Ver venda</a> }
                @else if (l.origem === 'PAGAMENTO') { <a class="small acc" routerLink="/financeiro/contas" [queryParams]="{ conta: l.parcela_id }">Ver conta</a> }
                @else if (l.origem === 'MANUAL' && !l.estornado) { <button type="button" class="small acc link" (click)="erro.set(null); estornando.set(l)">Estornar</button> }
                @else if (l.estornado) { <span class="small mut">Estornado</span> }
              </td>
            </tr>
          } @empty {
            @if (!lista.isLoading()) { <tr><td colspan="6" class="mut">Nenhum lançamento encontrado.</td></tr> } @else { <tr><td colspan="6" class="mut">Carregando…</td></tr> }
          }
        </tbody>
      </table>
      <div class="pager">
        <span>{{ lista.value()?.total ?? 0 }} lançamento(s)</span>
        <div class="pages">
          <button type="button" aria-label="Página anterior" (click)="pagina.set(pagina() - 1)" [disabled]="pagina() === 1"><app-icon name="chevron-left" [size]="16" /></button>
          <span>Página {{ pagina() }} de {{ totalPaginas() }}</span>
          <button type="button" aria-label="Próxima página" (click)="pagina.set(pagina() + 1)" [disabled]="pagina() >= totalPaginas()"><app-icon name="chevron-right" [size]="16" /></button>
        </div>
      </div>
      <p class="small mut">Nada é editado ou apagado depois de gravado: erros se corrigem com estorno. Vendas se estornam na Venda rápida e pagamentos, reabrindo a conta.</p>
    </div>
</div>

@if (estornando(); as l) {
  <div class="overlay"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="titulo-estorno-l">
    <div class="modal-head"><div class="grow"><h2 id="titulo-estorno-l">Estornar "{{ l.descricao }}"?</h2><p>{{ l.data | date: 'dd/MM/yyyy' }} · {{ l.tipo === 'RECEITA' ? '+' : '−' }} {{ reais(l.valor) }}</p></div>
      <button type="button" class="icon-btn" aria-label="Fechar" (click)="estornando.set(null)"><app-icon name="x" /></button></div>
    <p>Será gravado um lançamento inverso, com a data de hoje. O original continua registrado.</p>
    <div class="field"><label for="motivo-l">Motivo (opcional)</label><div class="input"><input #motivo id="motivo-l" maxlength="300" /></div></div>
    @if (erro()) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ erro() }}</span></div> }
    <div class="modal-foot"><button type="button" class="btn" (click)="estornando.set(null)">Cancelar</button>
      <button type="button" class="btn danger" (click)="estornar(l, motivo.value)">Estornar</button></div>
  </div></div>
}`,
})
export class Lancamentos {
  private readonly api = inject(FinanceiroService);
  protected readonly reais = reais;
  protected readonly nomeForma = NOME_FORMA;
  protected readonly nomeOrigem = NOME_ORIGEM;
  private readonly porPagina = 30;

  readonly busca = signal('');
  readonly filtroTipo = signal('');
  readonly pagina = signal(1);
  readonly lista = rxResource({
    params: () => ({ q: this.busca().trim(), tipo: this.filtroTipo(), pagina: this.pagina(), por_pagina: this.porPagina }),
    stream: ({ params }) => this.api.lancamentos(params),
  });
  readonly totalPaginas = computed(() => Math.max(1, Math.ceil((this.lista.value()?.total ?? 0) / this.porPagina)));

  readonly erro = signal<string | null>(null);
  readonly estornando = signal<Lancamento | null>(null);

  estornar(l: Lancamento, motivo: string): void {
    this.api.estornar(l.id, motivo.trim() || null).subscribe({
      next: () => {
        this.estornando.set(null);
        this.lista.reload();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }
}
