import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

/** Abas do Financeiro. */
@Component({
  selector: 'app-abas-financeiro',
  imports: [RouterLink],
  template: `
    <nav class="tabs" aria-label="Financeiro">
      <a routerLink="/financeiro/contas" [class.on]="atual() === 'contas'" [attr.aria-current]="atual() === 'contas' ? 'page' : null">Contas a pagar</a>
      <a routerLink="/financeiro/fluxo" [class.on]="atual() === 'fluxo'" [attr.aria-current]="atual() === 'fluxo' ? 'page' : null">Fluxo de caixa</a>
      <a routerLink="/financeiro/lancamentos" [class.on]="atual() === 'lanc'" [attr.aria-current]="atual() === 'lanc' ? 'page' : null">Lançamentos</a>
    </nav>
  `,
})
export class AbasFinanceiro {
  readonly atual = input<'contas' | 'fluxo' | 'lanc'>('contas');
}
