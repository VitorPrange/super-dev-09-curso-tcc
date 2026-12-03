import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

/** Abas de Produtos e estoque. */
@Component({
  selector: 'app-abas-estoque',
  imports: [RouterLink],
  template: `
    <nav class="tabs" aria-label="Produtos e estoque">
      <a routerLink="/produtos">Catálogo</a>
      <a routerLink="/estoque/movimentacoes" [class.on]="atual() === 'mov'" [attr.aria-current]="atual() === 'mov' ? 'page' : null">Movimentações</a>
      <a routerLink="/estoque/ajuste" [class.on]="atual() === 'ajuste'" [attr.aria-current]="atual() === 'ajuste' ? 'page' : null">Ajuste de estoque</a>
      <a routerLink="/estoque/saida" [class.on]="atual() === 'saida'" [attr.aria-current]="atual() === 'saida' ? 'page' : null">Saída manual</a>
      <a routerLink="/fornecedores">Fornecedores</a>
    </nav>
  `,
})
export class AbasEstoque {
  readonly atual = input<'mov' | 'ajuste' | 'saida'>('mov');
}
