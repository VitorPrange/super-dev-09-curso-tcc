import { Component, inject, input, output, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { reais } from '../core/api';
import { textoDecimal } from '../core/mascaras';
import { ProdutoLinha, ProdutosService } from '../core/produtos';
import { Icon } from './icon';

/** Campo "adicionar produto pelo nome ou código" com lista de resultados (P5, P6). */
@Component({
  selector: 'app-busca-produto',
  imports: [Icon],
  template: `
    <div class="rel">
      <label class="input white search"><app-icon name="search" class="mut" /><span class="sr-only">{{ rotulo() }}</span>
        <input [placeholder]="rotulo()" [value]="termo()" (input)="termo.set($any($event.target).value)" (keydown.escape)="termo.set('')" /></label>
      @if (termo().trim().length >= 2) {
        <div class="popover lista" role="listbox">
          @for (p of resultados.value()?.itens ?? []; track p.id) {
            <button type="button" class="item" role="option" (click)="escolher(p)">
              <span class="grow col" style="text-align:left"><span class="strong">{{ p.nome }}</span><span class="small mut">{{ textoDecimal(p.estoque_atual) }} {{ p.unidade_venda }} em estoque · {{ reais(p.preco_venda) }}</span></span>
            </button>
          } @empty {
            @if (!resultados.isLoading()) { <span class="item mut">Nenhum produto encontrado.</span> }
          }
        </div>
      }
    </div>
  `,
  styles: `:host { display: block; flex: 1; min-width: 260px; max-width: 560px; } .rel { position: relative; } .lista { position: absolute; top: 46px; left: 0; right: 0; z-index: 10; max-height: 300px; overflow: auto; } .item { width: 100%; background: none; border: 0; font: inherit; cursor: pointer; }`,
})
export class BuscaProduto {
  private readonly api = inject(ProdutosService);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;
  readonly rotulo = input('Adicionar produto pelo nome ou código');
  readonly escolhido = output<ProdutoLinha>();
  readonly termo = signal('');
  readonly resultados = rxResource({
    params: () => (this.termo().trim().length >= 2 ? this.termo().trim() : undefined),
    stream: ({ params }) => this.api.listar({ q: params, por_pagina: 10 }),
  });

  escolher(p: ProdutoLinha): void {
    this.escolhido.emit(p);
    this.termo.set('');
  }
}
