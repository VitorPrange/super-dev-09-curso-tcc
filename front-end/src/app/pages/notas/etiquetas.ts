import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';
import { Etiquetas as EtiquetasDados, PosNotaService } from '../../core/acompanhamento';
import { API_URL, mensagemDeErro, reais } from '../../core/api';
import { RevisaoService, numeroNota } from '../../core/notas';
import { Icon } from '../../shared/icon';
import { Steps } from '../../shared/steps';

/** N3 — Etapa 4 · Atualizar etiquetas. `estado` 'sucesso' = acabou de aplicar (Dec-9). */
@Component({
  selector: 'app-etiquetas',
  imports: [RouterLink, Icon, Steps],
  template: `
<div class="page">
  <div class="page-head no-print">
    <div class="grow"><h1>Atualize as etiquetas na loja</h1><p>Troque os preços nas prateleiras para combinar com o sistema.</p></div>
    @if (total()) { <button type="button" class="btn" (click)="imprimir()"><app-icon name="printer" />Imprimir etiquetas</button> }
  </div>
  <div class="no-print"><app-steps [atual]="4" /></div>

  @if (estado() === 'sucesso' && dados.value()?.estado === 'APLICADA') {
    <div class="alert ok no-print" role="status"><app-icon name="check-circle" /><span><span class="strong">Alterações aplicadas.</span> Catálogo, estoque e contas atualizados. Tudo foi registrado no histórico.</span></div>
  }
  @if (erro(); as e) { <div class="alert warn no-print" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
  @if (dados.error()) { <div class="alert warn" role="alert"><app-icon name="alert" /><span>As etiquetas só existem depois de aplicar a nota.</span></div> }

  @if (dados.value(); as d) {
    @if (!d.total) {
      <div class="card p24"><div class="empty"><span class="ico"><app-icon name="tag" [size]="32" /></span><h3 style="color:var(--ink)">Nenhum preço mudou nesta nota.</h3><p>Não há etiquetas para trocar.</p>
        @if (d.estado === 'APLICADA') { <button type="button" class="btn primary" [disabled]="ocupado()" (click)="concluir(true)">Concluir</button> }
        @else { <a class="btn" [routerLink]="['/notas', id()]">Ver a nota</a> }
      </div></div>
    } @else {
      <div class="card no-print">
        <div class="row sb"><h2>NF-e {{ numeroNota(nota.value()?.numero ?? null) }} • {{ nota.value()?.fornecedor_nome ?? '—' }}</h2><span class="small mut">{{ d.atualizadas }} de {{ d.total }} etiquetas atualizadas</span></div>
        <div class="progress" role="progressbar" [attr.aria-valuenow]="d.atualizadas" aria-valuemin="0" [attr.aria-valuemax]="d.total"><span [style.width.%]="(100 * d.atualizadas) / d.total"></span></div>
        <table class="table">
          <thead><tr><th>Produto</th><th>Preço antigo → novo</th><th>Unidade</th><th>Qtd. de etiquetas</th><th class="c">Etiqueta atualizada</th></tr></thead>
          <tbody>
            @for (e of d.itens; track e.produto_id) {
              <tr [class.tint]="e.atualizada">
                <td class="strong">{{ e.nome }} @if (e.preco_antes === null) { <span class="badge sm">Novo</span> }</td>
                <td>@if (e.preco_antes !== null) { <span class="strike">{{ reais(e.preco_antes) }}</span> } @else { — } →
                  <span class="strong" [class.acc]="e.preco_antes === null || e.preco_novo >= e.preco_antes" [class.red]="e.preco_antes !== null && e.preco_novo < e.preco_antes">{{ reais(e.preco_novo) }}</span></td>
                <td>{{ e.unidade_venda }}</td>
                <td><label class="input" style="width:90px;height:36px"><span class="sr-only">Quantidade de etiquetas de {{ e.nome }}</span>
                  <input type="number" min="0" max="999" [value]="e.quantidade" [disabled]="d.estado !== 'APLICADA'" (change)="quantidade(e.produto_id, $any($event.target).value)" /></label></td>
                <td class="c"><input type="checkbox" [checked]="e.atualizada" [disabled]="d.estado !== 'APLICADA'" [attr.aria-label]="'Etiqueta de ' + e.nome + ' atualizada'"
                  (change)="executar(api.marcar(notaId(), e.produto_id, { atualizada: $any($event.target).checked }))" /></td>
              </tr>
            }
          </tbody>
        </table>
        @if (d.estado === 'APLICADA') {
          @if (confirmar()) {
            <div class="alert warn"><app-icon name="alert" /><span class="grow">{{ d.total - d.atualizadas }} etiqueta(s) ainda não foram marcadas. Concluir mesmo assim?</span>
              <button type="button" class="btn sm" (click)="confirmar.set(false)">Voltar</button>
              <button type="button" class="btn sm primary" (click)="concluir(true)">Concluir mesmo assim</button></div>
          }
          <div class="row sb">
            <button type="button" class="btn ghost" [disabled]="ocupado()" (click)="executar(api.marcarTodas(notaId()))">Marcar todas como atualizadas</button>
            <div class="row"><a class="btn" routerLink="/notas">Fazer depois</a><button type="button" class="btn primary" [disabled]="ocupado()" (click)="concluir(false)">Concluir</button></div>
          </div>
          <p class="small mut">"Fazer depois" deixa a nota como "Etiquetas pendentes".</p>
        } @else {
          <div class="row sb"><span class="badge neu">Nota concluída</span><a class="btn" [routerLink]="['/notas', id()]">Ver a nota</a></div>
        }
      </div>

      <div class="card print-area">
        <div class="row sb no-print"><h3>Prévia da impressão</h3><span class="small mut">Nome, preço e unidade</span></div>
        <div class="row wrap g16">
          @for (e of impressas(); track $index) {
            <div class="label-tag">
              @if (loja.value(); as l) {
                <div class="row g6 loja">@if (l.tem_logo) { <img [src]="logoUrl" alt="" width="40" height="20" /> }<span class="tiny mut">{{ l.nome_loja }}{{ l.contato_loja ? ' · ' + l.contato_loja : '' }}</span></div>
              }
              <span class="small">{{ e.nome }}</span><span class="price">{{ reais(e.preco_novo) }}</span><span class="small mut">por {{ e.unidade_venda }}</span></div>
          }
        </div>
      </div>
    }
  }
</div>`,
  styles: `
    .label-tag { width: 190px; border: 1px dashed var(--line-strong); border-radius: var(--r); padding: 12px; display: flex; flex-direction: column; gap: 2px; background: var(--surface); break-inside: avoid; }
    .loja img { object-fit: contain; } .tiny { font-size: 11px; line-height: 14px; }
    .price { font-family: var(--font-display); font-size: 30px; line-height: 34px; font-weight: 600; }
    @media print { .no-print { display: none !important; } .print-area { border: 0; box-shadow: none; } }
  `,
})
export class Etiquetas {
  protected readonly api = inject(PosNotaService);
  private readonly revisao = inject(RevisaoService);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);
  private readonly http = inject(HttpClient);
  protected readonly reais = reais;
  protected readonly numeroNota = numeroNota;

  readonly id = input.required<string>();
  readonly estado = input<string>();
  readonly notaId = computed(() => Number(this.id()));

  readonly nota = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.revisao.nota(params) });
  readonly dados = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.api.etiquetas(params) });
  readonly total = computed(() => this.dados.value()?.total ?? 0);
  /** Nome, contato e logomarca da loja (C1) no alto de cada etiqueta. */
  readonly loja = rxResource({
    stream: () => this.http.get<{ nome_loja: string; contato_loja: string | null; tem_logo: boolean }>(`${API_URL}/config/loja`),
  });
  protected readonly logoUrl = `${API_URL}/config/logo`;
  readonly ocupado = signal(false);
  readonly erro = signal<string | null>(null);
  readonly confirmar = signal(false);

  /** Uma etiqueta por unidade pedida em "Qtd. de etiquetas". */
  readonly impressas = computed(() => (this.dados.value()?.itens ?? []).flatMap((e) => Array.from({ length: e.quantidade }, () => e)));

  executar(obs: Observable<EtiquetasDados>, depois?: () => void): void {
    this.ocupado.set(true);
    this.erro.set(null);
    obs.subscribe({
      next: (d) => {
        this.ocupado.set(false);
        this.dados.set(d);
        depois?.();
      },
      error: (e) => {
        this.ocupado.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  quantidade(produto: number, texto: string): void {
    const q = Number(texto);
    if (!Number.isInteger(q) || q < 0 || q > 999) {
      this.erro.set('A quantidade de etiquetas vai de 0 a 999.');
      return;
    }
    this.executar(this.api.marcar(this.notaId(), produto, { quantidade: q }));
  }

  concluir(mesmoAssim: boolean): void {
    const d = this.dados.value();
    if (!mesmoAssim && d && d.atualizadas < d.total) {
      this.confirmar.set(true);
      return;
    }
    this.executar(this.api.concluir(this.notaId()), () => this.router.navigate(['/notas', this.notaId()]));
  }

  imprimir(): void {
    this.document.defaultView?.print();
  }
}
