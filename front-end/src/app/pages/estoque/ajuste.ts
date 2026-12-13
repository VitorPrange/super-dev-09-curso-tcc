import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { Router } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { ProdutoLinha, ProdutosService } from '../../core/produtos';
import { EstoqueService, MOTIVOS_AJUSTE, arredondarQuantidade } from '../../core/vendas';
import { BuscaProduto } from '../../shared/busca-produto';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { Escolha, Opcao } from '../../shared/escolha';
import { AbasEstoque } from './abas';

interface Linha {
  produto: ProdutoLinha;
  contado: number | null;
  motivo: string;
}

/** P5 — Ajuste de estoque (contagem). Também é a entrada de estoque no modo "Manual". */
@Component({
  selector: 'app-ajuste',
  imports: [Icon, AbasEstoque, BuscaProduto, Escolha, Opcao, CampoMascara],
  template: `
<div class="page">
  <div class="page-head">
    <div class="grow"><h1>Ajuste de estoque</h1><p>Conte os produtos na prateleira e registre a diferença.</p></div>
  </div>
  <app-abas-estoque atual="ajuste" />
  @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
  @if (aviso(); as a) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ a }}</span></div> }
  <div class="split">
    <div class="card">
      <div class="row"><app-busca-produto (escolhido)="adicionar($event)" /></div>
      <table class="table">
        <thead><tr><th>Produto</th><th class="r">No sistema</th><th>Contagem</th><th class="r">Diferença</th><th>Motivo</th><th class="menu-cell"><span class="sr-only">Remover</span></th></tr></thead>
        <tbody>
          @for (l of linhas(); track l.produto.id; let i = $index) {
            @let d = diferenca(l);
            <tr>
              <td class="strong">{{ l.produto.nome }}</td>
              <td class="r">{{ textoDecimal(l.produto.estoque_atual) }}</td>
              <td><label class="input" style="width:100px;height:36px"><span class="sr-only">Contagem de {{ l.produto.nome }}</span>
                <input mascara="quantidade" inputmode="decimal" [numero]="l.contado" (input)="contar(i, $any($event.target).value)" /></label></td>
              <td class="r strong" [class.ok]="d > 0" [class.red]="d < 0" [class.mut]="!d">{{ d > 0 ? '+' : d < 0 ? '−' : '' }}{{ textoDecimal(abs(d)) }}</td>
              <td>@if (d) {
                <app-escolha style="width:170px" [compacto]="true" [rotulo]="'Motivo de ' + l.produto.nome" [valor]="l.motivo" (valorChange)="motivo(i, $any($event))">
                    @for (m of motivos; track m) { <app-opcao [valor]="m" [rotulo]="m" /> }
                  </app-escolha>
              } @else { <span class="mut">—</span> }</td>
              <td class="menu-cell"><button type="button" class="icon-btn" [attr.aria-label]="'Remover ' + l.produto.nome" (click)="remover(i)"><app-icon name="x" [size]="16" /></button></td>
            </tr>
          } @empty {
            <tr><td colspan="6" class="mut">Adicione os produtos que você contou.</td></tr>
          }
        </tbody>
      </table>
      <div class="field"><label for="obs-aj">Observação (opcional)</label><div class="input"><input id="obs-aj" maxlength="300" [value]="obs()" (input)="obs.set($any($event.target).value)" /></div></div>
    </div>
    <div class="card">
      <h2>Resumo</h2>
      <div class="kv"><span>Produtos contados</span><span>{{ linhas().length }}</span></div>
      <div class="kv"><span>Com diferença</span><span>{{ comDiferenca().length }}</span></div>
      <div class="kv"><span>Entradas</span><span class="ok">+{{ textoDecimal(entradas()) }}</span></div>
      <div class="kv"><span>Saídas</span><span class="red">−{{ textoDecimal(saidas()) }}</span></div>
      <div class="divider"></div>
      @if (linhas().length && !comDiferenca().length) { <p class="mut">Nada a ajustar: a contagem bate com o sistema.</p> }
      <label class="inner row top"><input type="checkbox" [checked]="autorizado()" (change)="autorizado.set($any($event.target).checked)" /><span class="small">Conferi a contagem e autorizo o ajuste.</span></label>
      <button type="button" class="btn primary block" [disabled]="!autorizado() || !comDiferenca().length || enviando()" (click)="confirmar()">Confirmar ajuste</button>
      <p class="small mut">Gera movimentações do tipo "Ajuste" e registra no histórico.</p>
    </div>
  </div>
</div>`,
})
export class Ajuste {
  private readonly api = inject(EstoqueService);
  private readonly router = inject(Router);
  protected readonly motivos = MOTIVOS_AJUSTE;
  protected readonly abs = Math.abs;
  protected readonly textoDecimal = textoDecimal;

  /** ?produto=<id>: vindo do detalhe do produto ("Ajustar estoque"), já entra na lista. */
  readonly produto = input<string>();
  private readonly produtos = inject(ProdutosService);

  readonly linhas = signal<Linha[]>([]);
  readonly obs = signal('');
  readonly autorizado = signal(false);
  readonly enviando = signal(false);
  readonly erro = signal<string | null>(null);
  readonly aviso = signal<string | null>(null);

  readonly comDiferenca = computed(() => this.linhas().filter((l) => this.diferenca(l) !== 0));
  readonly entradas = computed(() => arredondarQuantidade(this.comDiferenca().reduce((s, l) => s + Math.max(0, this.diferenca(l)), 0)));
  readonly saidas = computed(() => arredondarQuantidade(this.comDiferenca().reduce((s, l) => s + Math.max(0, -this.diferenca(l)), 0)));

  constructor() {
    effect(() => {
      const id = Number(this.produto());
      if (id) untracked(() => this.produtos.detalhe(id).subscribe((p) => this.adicionar(p)));
    });
  }

  diferenca(l: Linha): number {
    return l.contado === null ? 0 : arredondarQuantidade(l.contado - l.produto.estoque_atual);
  }

  adicionar(p: ProdutoLinha): void {
    this.aviso.set(null);
    if (this.linhas().some((l) => l.produto.id === p.id)) return;
    this.linhas.update((ls) => [...ls, { produto: p, contado: null, motivo: 'Contagem' }]);
  }
  contar(i: number, texto: string): void {
    const v = texto.trim() === '' ? null : Number(texto.replace(',', '.'));
    this.linhas.update((ls) => ls.map((l, j) => (j === i ? { ...l, contado: v === null || isNaN(v) || v < 0 ? null : v } : l)));
  }
  motivo(i: number, m: string): void {
    this.linhas.update((ls) => ls.map((l, j) => (j === i ? { ...l, motivo: m } : l)));
  }
  remover(i: number): void {
    this.linhas.update((ls) => ls.filter((_, j) => j !== i));
  }

  confirmar(): void {
    this.enviando.set(true);
    this.erro.set(null);
    const itens = this.comDiferenca().map((l) => ({ produto_id: l.produto.id, contado: l.contado!, motivo: l.motivo }));
    this.api.ajustar(itens, this.obs().trim() || null).subscribe({
      next: () => this.router.navigate(['/estoque/movimentacoes']),
      error: (e) => {
        this.enviando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
