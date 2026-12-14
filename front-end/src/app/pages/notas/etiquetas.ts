import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';
import { Etiquetas as EtiquetasDados, PosNotaService } from '../../core/acompanhamento';
import { mensagemDeErro, reais } from '../../core/api';
import { RevisaoService, numeroNota } from '../../core/notas';
import { Icon } from '../../shared/icon';
import { Steps } from '../../shared/steps';

/**
 * N3 — Etapa 4 · Atualizar etiquetas. Só um lembrete: lista os produtos cujo preço mudou (ou que entraram novos)
 * para trocar a etiqueta de preço na prateleira, e marca "trocada". O Pet Agro não imprime etiquetas.
 * `estado` 'sucesso' = acabou de aplicar (Dec-9).
 */
@Component({
  selector: 'app-etiquetas',
  imports: [RouterLink, Icon, Steps],
  template: `
<div class="page">
  <div class="page-head">
    <div class="grow"><h1>Atualize as etiquetas na loja</h1><p>Lembrete dos preços que mudaram: troque a etiqueta de preço na prateleira e marque aqui.</p></div>
    <a class="btn" routerLink="/notas"><app-icon name="arrow-left" />Notas fiscais</a>
  </div>
  <app-steps [atual]="4" />

  @if (estado() === 'sucesso' && dados.value()?.estado === 'APLICADA') {
    <div class="alert ok" role="status"><app-icon name="check-circle" /><span><span class="strong">Alterações aplicadas.</span> Catálogo, estoque e contas atualizados. Tudo foi registrado no histórico.</span></div>
  }
  @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
  @if (dados.error()) { <div class="alert err" role="alert"><app-icon name="alert" /><span>As etiquetas só existem depois de aplicar a nota.</span></div> }

  @if (dados.value(); as d) {
    @if (!d.total) {
      <div class="card p24"><div class="empty"><span class="ico"><app-icon name="tag" [size]="32" /></span><h3>Nenhum preço mudou nesta nota.</h3><p>Não há etiquetas para trocar.</p>
        @if (d.estado === 'APLICADA') { <button type="button" class="btn primary" [disabled]="ocupado()" (click)="concluir(true)">Concluir</button> }
        @else { <a class="btn" [routerLink]="['/notas', id()]">Ver a nota</a> }
      </div></div>
    } @else {
      <div class="card">
        <div class="row sb"><h2>NF-e {{ numeroNota(nota.value()?.numero ?? null) }} · {{ nota.value()?.fornecedor_nome ?? '—' }}</h2><span class="small mut">{{ d.atualizadas }} de {{ d.total }} etiquetas trocadas</span></div>
        <div class="progress" role="progressbar" aria-label="Etiquetas trocadas" [attr.aria-valuenow]="d.atualizadas" aria-valuemin="0" [attr.aria-valuemax]="d.total"><span [style.width.%]="(100 * d.atualizadas) / d.total"></span></div>
        <table class="table">
          <thead><tr><th>Produto</th><th>Preço antigo → novo</th><th>Unidade</th><th class="c">Etiqueta trocada</th></tr></thead>
          <tbody>
            @for (e of d.itens; track e.produto_id) {
              <tr [class.tint]="e.atualizada">
                <td class="strong">{{ e.nome }} @if (e.preco_antes === null) { <span class="badge sm">Novo</span> }</td>
                <td>@if (e.preco_antes !== null) { <span class="strike">{{ reais(e.preco_antes) }}</span> } @else { — } →
                  <span class="strong" [class.acc]="e.preco_antes === null || e.preco_novo >= e.preco_antes" [class.red]="e.preco_antes !== null && e.preco_novo < e.preco_antes">{{ reais(e.preco_novo) }}</span></td>
                <td>{{ e.unidade_venda }}</td>
                <td class="c"><input type="checkbox" [checked]="e.atualizada" [disabled]="d.estado !== 'APLICADA'" [attr.aria-label]="'Etiqueta de ' + e.nome + ' trocada'"
                  (change)="executar(api.marcar(notaId(), e.produto_id, $any($event.target).checked))" /></td>
              </tr>
            }
          </tbody>
        </table>
        @if (d.estado === 'APLICADA') {
          @if (confirmar()) {
            <div class="alert warn"><app-icon name="alert" /><span class="grow">{{ d.total - d.atualizadas }} etiqueta(s) ainda não foram marcadas como trocadas. Concluir mesmo assim?</span>
              <button type="button" class="btn sm" (click)="confirmar.set(false)">Voltar</button>
              <button type="button" class="btn sm primary" (click)="concluir(true)">Concluir mesmo assim</button></div>
          }
          <div class="row sb">
            <button type="button" class="btn ghost" [disabled]="ocupado()" (click)="executar(api.marcarTodas(notaId()))">Marcar todas como trocadas</button>
            <div class="row"><a class="btn" routerLink="/notas">Fazer depois</a><button type="button" class="btn primary" [disabled]="ocupado()" (click)="concluir(false)">Concluir</button></div>
          </div>
          <p class="small mut">"Fazer depois" deixa a nota como "Etiquetas pendentes", e o Início continua lembrando.</p>
        } @else {
          <div class="row sb"><span class="badge neu">Nota concluída</span><a class="btn" [routerLink]="['/notas', id()]">Ver a nota</a></div>
        }
      </div>
    }
  }
</div>`,
})
export class Etiquetas {
  protected readonly api = inject(PosNotaService);
  private readonly revisao = inject(RevisaoService);
  private readonly router = inject(Router);
  protected readonly reais = reais;
  protected readonly numeroNota = numeroNota;

  readonly id = input.required<string>();
  readonly estado = input<string>();
  readonly notaId = computed(() => Number(this.id()));

  readonly nota = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.revisao.nota(params) });
  readonly dados = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.api.etiquetas(params) });
  readonly ocupado = signal(false);
  readonly erro = signal<string | null>(null);
  readonly confirmar = signal(false);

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

  concluir(mesmoAssim: boolean): void {
    const d = this.dados.value();
    if (!mesmoAssim && d && d.atualizadas < d.total) {
      this.confirmar.set(true);
      return;
    }
    this.executar(this.api.concluir(this.notaId()), () => this.router.navigate(['/notas', this.notaId()]));
  }
}
