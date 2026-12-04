import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

type Aba = 'catalogo' | 'mov' | 'ajuste' | 'saida' | 'fornecedores';

/** Abas de "Produtos e estoque" (item do menu lateral). Usadas nas 5 telas do grupo. */
@Component({
  selector: 'app-abas-estoque',
  imports: [RouterLink],
  template: `
    <nav class="tabs" aria-label="Produtos e estoque">
      @for (a of abas; track a[0]) {
        <a [routerLink]="a[1]" [class.on]="atual() === a[0]" [attr.aria-current]="atual() === a[0] ? 'page' : null">{{ a[2] }}</a>
      }
    </nav>
  `,
})
export class AbasEstoque {
  readonly atual = input.required<Aba>();
  protected readonly abas: [Aba, string, string][] = [
    ['catalogo', '/produtos', 'Catálogo'],
    ['mov', '/estoque/movimentacoes', 'Movimentações'],
    ['ajuste', '/estoque/ajuste', 'Ajuste de estoque'],
    ['saida', '/estoque/saida', 'Saída manual'],
    ['fornecedores', '/fornecedores', 'Fornecedores'],
  ];
}
