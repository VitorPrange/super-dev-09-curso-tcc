import { Component, computed, input } from '@angular/core';
import { Icon } from './icon';

export type Tom = 'acc' | 'amb' | 'red' | 'ok';

/**
 * Um campo do quadro de totais (KPI). Vai num elemento nativo, para o quadro continuar sendo
 * uma grade de irmãos (`.totals > .metric`):
 *   - `<a appTotal routerLink=…>` quando o número leva a outra tela;
 *   - `<button appTotal (click)=…>` quando ele filtra a lista da própria tela (`[ativo]` marca o filtro ligado);
 *   - `<div appTotal>` quando é só informação.
 * Regra do sistema: se existe um filtro que mostra exatamente esse número, o total é clicável.
 */
@Component({
  selector: '[appTotal]',
  imports: [Icon],
  host: {
    class: 'card metric',
    '[class.on]': 'ativo()',
    '[attr.aria-pressed]': 'ativo() ?? null',
  },
  template: `
    <div class="row sb"><span class="small mut">{{ rotulo() }}</span><app-icon [name]="icone()" [class.acc]="tom() === 'acc'" [class.amb]="tom() === 'amb'" [class.red]="tom() === 'red'" [class.ok]="tom() === 'ok'" [size]="16" /></div>
    <div class="num" [style.--letras]="texto().length" [class.acc]="tomValor() === 'acc'" [class.amb]="tomValor() === 'amb'" [class.red]="tomValor() === 'red'" [class.ok]="tomValor() === 'ok'">{{ texto() }}</div>
    @if (legenda()) { <span class="small mut">{{ legenda() }}</span> }
  `,
})
export class Total {
  readonly rotulo = input.required<string>();
  readonly valor = input<string | number | null | undefined>();
  readonly legenda = input<string | null>();
  readonly icone = input.required<string>();
  /** Cor do ícone (o assunto). */
  readonly tom = input<Tom>('acc');
  /** Cor do número (só quando o próprio valor pede atenção: atrasado, sem estoque…). */
  readonly tomValor = input<Tom | null>(null);
  /** Só nos totais que filtram: o filtro deste total está ligado. */
  readonly ativo = input<boolean | undefined>(undefined);
  /** O tamanho do texto vai para o CSS, que diminui a letra quando o valor não cabe no campo. */
  protected readonly texto = computed(() => String(this.valor() ?? '…'));
}
