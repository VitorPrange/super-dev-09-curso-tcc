import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { FornecedoresService, VinculoFornecedor, formatarCnpj } from '../../core/financeiro';
import { textoDecimal } from '../../core/mascaras';
import { NOME_ESTADO, numeroNota } from '../../core/notas';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { Total } from '../../shared/total';

type Aba = 'produtos' | 'notas' | 'contas';

/** S2 — Detalhe do fornecedor: produtos vinculados (fator), notas e contas. */
@Component({
  selector: 'app-fornecedor-detalhe',
  imports: [RouterLink, Icon, DatePipe, Total, CampoMascara],
  styles: `.link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }`,
  template: `
<div class="page">
  @if (forn.value(); as f) {
    <div class="page-head">
      <div class="grow"><h1>{{ f.apelido || f.nome }}</h1><p>{{ f.nome }} · CNPJ {{ cnpj(f.cnpj) }}</p></div>
      <a class="btn" routerLink="/fornecedores"><app-icon name="arrow-left" />Fornecedores</a>
      <button type="button" class="btn" (click)="erro.set(null); editandoApelido.set(true)"><app-icon name="edit" [size]="16" />Editar apelido</button>
    </div>
    <div class="totals">
      <button type="button" appTotal rotulo="Produtos vinculados" icone="package" [valor]="f.produtos_vinculados" legenda="Ver os vínculos"
        [ativo]="aba() === 'produtos'" (click)="aba.set('produtos')"></button>
      <button type="button" appTotal rotulo="Notas recebidas" icone="file" [valor]="f.notas" [legenda]="f.primeira_nota_em ? 'desde ' + (f.primeira_nota_em | date: formatoMes) : null"
        [ativo]="aba() === 'notas'" (click)="aba.set('notas')"></button>
      <button type="button" appTotal rotulo="Contas em aberto" icone="cash" [valor]="reais(f.contas_abertas)" [legenda]="f.proximo_vencimento ? 'próxima em ' + (f.proximo_vencimento | date: 'dd/MM') : null"
        [ativo]="aba() === 'contas'" (click)="aba.set('contas')"></button>
    </div>
    @if (erro() && !editandoApelido() && !editandoFator()) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ erro() }}</span></div> }
    <div class="tabs" role="tablist" aria-label="Abas do fornecedor">
      @for (a of abas; track a[0]) {
        <button type="button" role="tab" [class.on]="aba() === a[0]" [attr.aria-selected]="aba() === a[0]" (click)="aba.set(a[0])">{{ a[1] }}</button>
      }
    </div>
    <div class="card">
      @switch (aba()) {
        @case ('produtos') {
          <table class="table">
            <thead><tr><th>Código no fornecedor</th><th>Produto no Pet Agro</th><th class="r">Fator</th><th class="r">Último custo</th><th class="r"><span class="sr-only">Ações</span></th></tr></thead>
            <tbody>
              @for (v of vinculos.value() ?? []; track v.id) {
                <tr><td class="mono">{{ v.codigo_fornecedor }}</td>
                  <td><a class="strong" [routerLink]="['/produtos', v.produto_id]">{{ v.produto_nome }}</a></td>
                  <td class="r">{{ textoDecimal(v.fator_conversao) }}</td>
                  <td class="r">{{ v.ultimo_custo != null ? reais(round(v.ultimo_custo * 100)) : '—' }}</td>
                  <td class="r"><button type="button" class="small acc link" (click)="abrirFator(v)">Editar fator</button> ·
                    <button type="button" class="small red link" (click)="erro.set(null); removendo.set(v)">Remover vínculo</button></td></tr>
              } @empty { <tr><td colspan="5" class="mut">Nenhum produto vinculado a este fornecedor.</td></tr> }
            </tbody>
          </table>
          <p class="small mut">Fator 12: a nota vem em caixa com 12 e você vende por unidade. Mudar o fator vale para as próximas notas. Mesclar fornecedores duplicados: futuro.</p>
        }
        @case ('notas') {
          <table class="table">
            <thead><tr><th>Nota</th><th>Emitida</th><th>Situação</th><th class="r">Valor</th></tr></thead>
            <tbody>
              @for (n of notas.value() ?? []; track n.id) {
                <tr><td><a class="strong" [routerLink]="['/notas', n.id]">NF-e {{ numeroNota(n.numero) }}</a></td><td>{{ (n.emitida_em ?? n.recebida_em) | date: 'dd/MM/yyyy' }}</td>
                  <td>{{ nomeEstado[n.estado] }}</td><td class="r">{{ reais(n.valor_total) }}</td></tr>
              } @empty { <tr><td colspan="4" class="mut">Nenhuma nota deste fornecedor.</td></tr> }
            </tbody>
          </table>
        }
        @case ('contas') {
          <table class="table">
            <thead><tr><th>Vencimento</th><th>Nota / parcela</th><th class="r">Valor</th><th>Situação</th><th class="r"><span class="sr-only">Ações</span></th></tr></thead>
            <tbody>
              @for (c of contas.value() ?? []; track c.id) {
                <tr [class.muted]="c.situacao === 'PAGA'"><td>{{ c.vencimento | date: 'dd/MM/yyyy' }}</td>
                  <td>{{ c.manual ? (c.descricao ?? 'Manual') : 'NF ' + numeroNota(c.nota_numero) + (c.parcela_de ? ' · ' + c.parcela_de : '') }}</td>
                  <td class="r">{{ reais(c.valor) }}</td>
                  <td>@switch (c.situacao) { @case ('PAGA') { <span class="badge">Paga em {{ c.paga_em | date: 'dd/MM' }}</span> } @case ('ATRASADA') { <span class="badge red">Atrasada</span> } @case ('VENCE_HOJE') { <span class="badge amb">Vence hoje</span> } @default { <span class="badge neu">Em aberto</span> } }</td>
                  <td class="r">@if (c.situacao !== 'PAGA') { <a class="btn sm" routerLink="/financeiro/contas" [queryParams]="{ conta: c.id }">Registrar pagamento</a> }</td></tr>
              } @empty { <tr><td colspan="5" class="mut">Nenhuma conta deste fornecedor.</td></tr> }
            </tbody>
          </table>
        }
      }
    </div>

    @if (editandoApelido()) {
      <div class="overlay"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="titulo-apelido">
        <div class="modal-head"><div class="grow"><h2 id="titulo-apelido">Apelido do fornecedor</h2><p>{{ f.nome }}</p></div>
          <button type="button" class="icon-btn" aria-label="Fechar" (click)="editandoApelido.set(false)"><app-icon name="x" /></button></div>
        <div class="field"><label for="apelido">Apelido (vazio usa a razão social)</label><div class="input"><input #ap id="apelido" maxlength="60" style="text-transform:uppercase" [value]="f.apelido ?? ''" /></div></div>
        @if (erro()) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ erro() }}</span></div> }
        <div class="modal-foot"><button type="button" class="btn" (click)="editandoApelido.set(false)">Cancelar</button>
          <button type="button" class="btn primary" (click)="salvarApelido(ap.value)">Salvar</button></div>
      </div></div>
    }
  } @else if (forn.error()) {
    <div class="empty"><h3>Fornecedor não encontrado</h3><a class="btn" routerLink="/fornecedores">Voltar aos fornecedores</a></div>
  }
</div>

@if (editandoFator(); as v) {
  <div class="overlay"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="titulo-fator">
    <div class="modal-head"><div class="grow"><h2 id="titulo-fator">Fator do código {{ v.codigo_fornecedor }}</h2><p>{{ v.produto_nome }}</p></div>
      <button type="button" class="icon-btn" aria-label="Fechar" (click)="editandoFator.set(null)"><app-icon name="x" /></button></div>
    <div class="field"><label for="fator">Quantas unidades de venda vêm em 1 unidade da nota</label><div class="input"><input #fat id="fator" mascara="fator" inputmode="decimal" [numero]="v.fator_conversao" /></div>
      <span class="hint">Vale para as próximas notas. O que já entrou no estoque não muda.</span></div>
    @if (erro()) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ erro() }}</span></div> }
    <div class="modal-foot"><button type="button" class="btn" (click)="editandoFator.set(null)">Cancelar</button>
      <button type="button" class="btn primary" (click)="salvarFator(v, fat.value)">Salvar fator</button></div>
  </div></div>
}

@if (removendo(); as v) {
  <div class="overlay"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="titulo-remover">
    <div class="modal-head"><div class="grow"><h2 id="titulo-remover">Remover o vínculo {{ v.codigo_fornecedor }}?</h2><p>{{ v.produto_nome }}</p></div>
      <button type="button" class="icon-btn" aria-label="Fechar" (click)="removendo.set(null)"><app-icon name="x" /></button></div>
    <p>Estoque e notas passadas não mudam. Na próxima nota, este código aparece como produto novo e você escolhe de novo.</p>
    <div class="modal-foot"><button type="button" class="btn" (click)="removendo.set(null)">Cancelar</button>
      <button type="button" class="btn danger" (click)="remover(v)">Remover vínculo</button></div>
  </div></div>
}`,
})
export class FornecedorDetalhe {
  private readonly api = inject(FornecedoresService);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;
  protected readonly cnpj = formatarCnpj;
  protected readonly numeroNota = numeroNota;
  protected readonly nomeEstado = NOME_ESTADO;
  protected readonly round = Math.round;
  protected readonly abas: [Aba, string][] = [['produtos', 'Produtos vinculados'], ['notas', 'Notas'], ['contas', 'Contas']];

  readonly id = input.required<string>();
  private readonly num = computed(() => Number(this.id()));

  protected readonly formatoMes = "MMMM 'de' yyyy";
  readonly aba = signal<Aba>('produtos');
  readonly erro = signal<string | null>(null);
  readonly editandoApelido = signal(false);
  readonly editandoFator = signal<VinculoFornecedor | null>(null);
  readonly removendo = signal<VinculoFornecedor | null>(null);

  readonly forn = rxResource({ params: () => this.num(), stream: ({ params }) => this.api.detalhe(params) });
  readonly vinculos = rxResource({ params: () => this.num(), stream: ({ params }) => this.api.vinculos(params) });
  readonly notas = rxResource({
    params: () => (this.aba() === 'notas' ? this.num() : undefined),
    stream: ({ params }) => this.api.notas(params),
  });
  readonly contas = rxResource({
    params: () => (this.aba() === 'contas' ? this.num() : undefined),
    stream: ({ params }) => this.api.contas(params),
  });

  salvarApelido(valor: string): void {
    this.api.apelido(this.num(), valor.trim().toUpperCase() || null).subscribe({
      next: (f) => {
        this.forn.set(f);
        this.editandoApelido.set(false);
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  abrirFator(v: VinculoFornecedor): void {
    this.erro.set(null);
    this.editandoFator.set(v);
  }

  salvarFator(v: VinculoFornecedor, texto: string): void {
    const fator = Number(texto.replace(',', '.'));
    if (!(fator > 0)) {
      this.erro.set('O fator precisa ser maior que zero.');
      return;
    }
    this.api.fator(this.num(), v.id, fator).subscribe({
      next: () => {
        this.editandoFator.set(null);
        this.vinculos.reload();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  remover(v: VinculoFornecedor): void {
    this.api.removerVinculo(this.num(), v.id).subscribe({
      next: () => {
        this.removendo.set(null);
        this.vinculos.reload();
        this.forn.reload();
      },
      error: (e) => {
        this.removendo.set(null);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
