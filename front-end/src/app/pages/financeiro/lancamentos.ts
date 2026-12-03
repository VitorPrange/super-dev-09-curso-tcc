import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { FinanceiroService, Lancamento, NOME_ORIGEM, TipoLancamento } from '../../core/financeiro';
import { paraCentavos } from '../../core/notas';
import { FormaPagamento, NOME_FORMA } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { AbasFinanceiro } from './abas';
import { hojeIso } from './contas';

const FORMAS: FormaPagamento[] = ['DINHEIRO', 'PIX', 'BOLETO', 'TRANSFERENCIA', 'DEBITO', 'CREDITO', 'OUTRO'];

/** F4 — Lançamentos manuais. Os automáticos aparecem travados, com link para a origem. */
@Component({
  selector: 'app-lancamentos',
  imports: [RouterLink, Icon, DatePipe, AbasFinanceiro],
  styles: `.link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; } .estornado { text-decoration: line-through; }`,
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Financeiro</h1><p>Contas a pagar, fluxo de caixa e lançamentos da loja.</p></div></div>
  <app-abas-financeiro atual="lanc" />
  <div class="split">
    <div class="card">
      <div class="row">
        <label class="input white search grow"><app-icon name="search" class="mut" /><span class="sr-only">Buscar lançamento</span>
          <input placeholder="Buscar por descrição ou categoria" [value]="busca()" (change)="busca.set($any($event.target).value); pagina.set(1)" /></label>
        <label class="input white"><span class="sr-only">Tipo</span>
          <select [value]="filtroTipo()" (change)="filtroTipo.set($any($event.target).value); pagina.set(1)">
            <option value="">Tipo: todos</option><option value="RECEITA">Receitas</option><option value="DESPESA">Despesas</option>
          </select></label>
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
              <td class="r" [class.acc]="l.tipo === 'RECEITA' && !l.travado" [class.red]="l.tipo === 'DESPESA' && !l.travado">{{ l.tipo === 'RECEITA' ? '+' : '−' }} {{ reais(l.valor) }}</td>
              <td>
                @if (l.origem === 'VENDA') { <a class="small acc" routerLink="/venda">Ver venda</a> }
                @else if (l.origem === 'PAGAMENTO') { <a class="small acc" routerLink="/financeiro/contas" [queryParams]="{ conta: l.parcela_id }">Ver conta</a> }
                @else if (l.origem === 'MANUAL' && !l.estornado) { <button type="button" class="small acc link" (click)="erro.set(null); estornando.set(l)">Estornar</button> }
                @else if (l.estornado) { <span class="small mut">Estornado</span> }
              </td>
            </tr>
          } @empty {
            @if (!lista.isLoading()) { <tr><td colspan="6" class="mut">Nenhum lançamento encontrado.</td></tr> }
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
      <p class="small mut">Nada é editado ou apagado depois de gravado: erros se corrigem com estorno ou novo lançamento. Vendas se estornam na Venda rápida e pagamentos, reabrindo a conta.</p>
    </div>

    <form class="card p24" (submit)="$event.preventDefault(); salvar()">
      <h2>Novo lançamento</h2>
      @if (salvo(); as s) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ s }}</span></div> }
      <div class="chips" role="radiogroup" aria-label="Tipo do lançamento">
        <button type="button" class="chip" role="radio" [class.on]="tipo() === 'RECEITA'" [attr.aria-checked]="tipo() === 'RECEITA'" (click)="tipo.set('RECEITA')">Receita</button>
        <button type="button" class="chip" role="radio" [class.on]="tipo() === 'DESPESA'" [attr.aria-checked]="tipo() === 'DESPESA'" (click)="tipo.set('DESPESA')">Despesa</button>
      </div>
      <div class="field"><label for="l-desc">Descrição</label><div class="input"><input id="l-desc" maxlength="200" placeholder="Ex.: Conta de água" [value]="descricao()" (input)="descricao.set($any($event.target).value)" /></div></div>
      <div class="grid-2">
        <div class="field"><label for="l-data">Data</label><div class="input"><input id="l-data" type="date" [value]="data()" (change)="data.set($any($event.target).value)" /></div></div>
        <div class="field"><label for="l-valor">Valor</label><div class="input"><span class="suf">R$</span><input id="l-valor" inputmode="decimal" placeholder="0,00" [value]="valor()" (input)="valor.set($any($event.target).value)" /></div></div>
      </div>
      <div class="field"><label for="l-cat">Categoria financeira</label><div class="input"><input id="l-cat" list="categorias-fin" maxlength="40" [value]="categoria()" (input)="categoria.set($any($event.target).value)" /></div>
        <datalist id="categorias-fin">@for (c of categorias.value() ?? []; track c) { <option [value]="c"></option> }</datalist>
        <span class="hint">Escolha uma ou digite uma nova: Vendas, Fornecedores, Energia, Salários, Outros…</span></div>
      <div class="field"><label for="l-forma">Forma de pagamento</label><div class="input">
        <select id="l-forma" [value]="forma()" (change)="forma.set($any($event.target).value)">
          <option value="">Não informar</option>
          @for (f of formas; track f) { <option [value]="f">{{ nomeForma[f] }}</option> }
        </select></div></div>
      @if (erro() && !estornando()) { <div class="alert warn" role="alert"><app-icon name="alert" /><span>{{ erro() }}</span></div> }
      <button type="submit" class="btn primary block" [disabled]="enviando()">Salvar lançamento</button>
    </form>
  </div>
</div>

@if (estornando(); as l) {
  <div class="overlay"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="titulo-estorno-l">
    <div class="modal-head"><div class="grow"><h2 id="titulo-estorno-l">Estornar "{{ l.descricao }}"?</h2><p>{{ l.data | date: 'dd/MM/yyyy' }} · {{ l.tipo === 'RECEITA' ? '+' : '−' }} {{ reais(l.valor) }}</p></div>
      <button type="button" class="icon-btn" aria-label="Fechar" (click)="estornando.set(null)"><app-icon name="x" /></button></div>
    <p>Será gravado um lançamento inverso, com a data de hoje. O original continua registrado.</p>
    <div class="field"><label for="motivo-l">Motivo (opcional)</label><div class="input"><input #motivo id="motivo-l" maxlength="300" /></div></div>
    @if (erro()) { <div class="alert warn" role="alert"><app-icon name="alert" /><span>{{ erro() }}</span></div> }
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
  protected readonly formas = FORMAS;
  private readonly porPagina = 30;

  readonly busca = signal('');
  readonly filtroTipo = signal('');
  readonly pagina = signal(1);
  readonly lista = rxResource({
    params: () => ({ q: this.busca().trim(), tipo: this.filtroTipo(), pagina: this.pagina(), por_pagina: this.porPagina }),
    stream: ({ params }) => this.api.lancamentos(params),
  });
  readonly categorias = rxResource({ stream: () => this.api.categorias() });
  readonly totalPaginas = computed(() => Math.max(1, Math.ceil((this.lista.value()?.total ?? 0) / this.porPagina)));

  readonly tipo = signal<TipoLancamento>('DESPESA');
  readonly descricao = signal('');
  readonly data = signal(hojeIso());
  readonly valor = signal('');
  readonly categoria = signal('Outros');
  readonly forma = signal<FormaPagamento | ''>('');
  readonly enviando = signal(false);
  readonly erro = signal<string | null>(null);
  readonly salvo = signal<string | null>(null);
  readonly estornando = signal<Lancamento | null>(null);

  salvar(): void {
    const valor = paraCentavos(this.valor());
    if (!this.descricao().trim() || !valor || valor <= 0 || !this.categoria().trim()) {
      this.erro.set('Preencha descrição, valor e categoria.');
      return;
    }
    this.enviando.set(true);
    this.erro.set(null);
    this.api.lancar({
      tipo: this.tipo(), descricao: this.descricao().trim(), valor, data: this.data() || null,
      categoria: this.categoria().trim(), forma_pagamento: this.forma() || null, observacao: null,
    }).subscribe({
      next: (l) => {
        this.enviando.set(false);
        this.salvo.set(`Lançamento "${l.descricao}" salvo.`);
        this.descricao.set('');
        this.valor.set('');
        this.lista.reload();
        this.categorias.reload();
      },
      error: (e) => {
        this.enviando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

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
