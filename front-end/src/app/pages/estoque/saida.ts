import { Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { ProdutoLinha } from '../../core/produtos';
import { EstoqueService, MOTIVOS_SAIDA } from '../../core/vendas';
import { BuscaProduto } from '../../shared/busca-produto';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { Escolha, Opcao } from '../../shared/escolha';
import { AbasEstoque } from './abas';

interface Linha {
  produto: ProdutoLinha;
  quantidade: number;
  motivo: string;
  observacao: string;
}

/** P6 — Saída manual: perda, uso interno, devolução ao fornecedor (venda é pela P7). */
@Component({
  selector: 'app-saida',
  imports: [RouterLink, Icon, AbasEstoque, BuscaProduto, Escolha, Opcao, CampoMascara],
  template: `
<div class="page">
  <div class="page-head">
    <div class="grow"><h1>Saída manual</h1><p>Para saídas que não são venda: perda, uso interno, devolução ao fornecedor.</p></div>
    <a class="btn" routerLink="/venda"><app-icon name="scan" [size]="16" />Ir para a venda rápida</a>
  </div>
  <app-abas-estoque atual="saida" />
  @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
  <div class="card">
    <div class="row"><app-busca-produto (escolhido)="adicionar($event)" /></div>
    <table class="table">
      <thead><tr><th>Produto</th><th>Quantidade</th><th>Tipo</th><th>Observação</th><th class="menu-cell"><span class="sr-only">Remover</span></th></tr></thead>
      <tbody>
        @for (l of linhas(); track l.produto.id; let i = $index) {
          @let falta = !negativo() && l.quantidade > l.produto.estoque_atual;
          <tr [class.hl]="falta">
            <td><span class="strong">{{ l.produto.nome }}</span>
              @if (falta) { <div class="small red mt8">Saldo insuficiente: {{ textoDecimal(l.produto.estoque_atual) }} em estoque</div> }</td>
            <td><label class="input" [class.err]="falta" style="width:100px;height:36px"><span class="sr-only">Quantidade</span>
              <input mascara="quantidade" inputmode="decimal" [numero]="l.quantidade" (input)="mudar(i, 'quantidade', $any($event.target).value)" /></label></td>
            <td><app-escolha style="width:200px" [compacto]="true" [rotulo]="'Tipo de saída de ' + l.produto.nome" [valor]="l.motivo" (valorChange)="mudar(i, 'motivo', $any($event))">
                @for (m of motivos; track m) { <app-opcao [valor]="m" [rotulo]="m" /> }
              </app-escolha></td>
            <td><label class="input" style="height:36px"><span class="sr-only">Observação</span>
              <input placeholder="Opcional" maxlength="300" [value]="l.observacao" (input)="mudar(i, 'observacao', $any($event.target).value)" /></label></td>
            <td class="menu-cell"><button type="button" class="icon-btn" [attr.aria-label]="'Remover ' + l.produto.nome" (click)="remover(i)"><app-icon name="x" [size]="16" /></button></td>
          </tr>
        } @empty {
          <tr><td colspan="5" class="mut">Adicione os produtos que saíram.</td></tr>
        }
      </tbody>
    </table>
    <div class="row sb">
      <span class="small mut">Saldo insuficiente bloqueia a linha, a menos que "Permitir saldo negativo" esteja ligado em Configurações → Estoque e vendas. A data é a de hoje.</span>
      <button type="button" class="btn primary" [disabled]="!podeRegistrar() || enviando()" (click)="registrar()">Registrar saída</button>
    </div>
  </div>
</div>`,
})
export class Saida {
  private readonly api = inject(EstoqueService);
  private readonly router = inject(Router);
  protected readonly motivos = MOTIVOS_SAIDA;
  protected readonly textoDecimal = textoDecimal;

  readonly config = rxResource({ stream: () => this.api.config() });
  readonly negativo = computed(() => this.config.value()?.permitir_saldo_negativo ?? false);
  readonly linhas = signal<Linha[]>([]);
  readonly enviando = signal(false);
  readonly erro = signal<string | null>(null);
  readonly podeRegistrar = computed(
    () => this.linhas().length > 0 && this.linhas().every((l) => l.quantidade > 0 && (this.negativo() || l.quantidade <= l.produto.estoque_atual)),
  );

  adicionar(p: ProdutoLinha): void {
    if (this.linhas().some((l) => l.produto.id === p.id)) return;
    this.linhas.update((ls) => [...ls, { produto: p, quantidade: 1, motivo: 'Uso interno', observacao: '' }]);
  }
  mudar(i: number, campo: 'quantidade' | 'motivo' | 'observacao', valor: string): void {
    this.linhas.update((ls) =>
      ls.map((l, j) => (j !== i ? l : campo === 'quantidade' ? { ...l, quantidade: Number(valor.replace(',', '.')) || 0 } : { ...l, [campo]: valor })),
    );
  }
  remover(i: number): void {
    this.linhas.update((ls) => ls.filter((_, j) => j !== i));
  }

  registrar(): void {
    this.enviando.set(true);
    this.erro.set(null);
    this.api
      .saida(this.linhas().map((l) => ({ produto_id: l.produto.id, quantidade: l.quantidade, motivo: l.motivo, observacao: l.observacao.trim() || null })))
      .subscribe({
        next: () => this.router.navigate(['/estoque/movimentacoes']),
        error: (e) => {
          this.enviando.set(false);
          this.erro.set(mensagemDeErro(e));
        },
      });
  }
}
