import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TestesService, VERSOES_INICIO } from '../../core/testes';
import { Icon } from '../../shared/icon';
import { ConfigNav } from './config-nav';
import { Popular } from './popular';

/** Testes — dados de demonstração e qual versão do Início usar, para comparar antes de decidir. */
@Component({
  selector: 'app-cfg-testes',
  imports: [ConfigNav, Icon, Popular, RouterLink],
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Testes</h1><p>Encha o sistema para uma demonstração e experimente versões diferentes de uma tela.</p></div>
    <a class="btn primary" routerLink="/inicio"><app-icon name="home" />Abrir o Início</a></div>
  <div class="cfg">
    <app-config-nav />
    <div class="cfg-body">
      <app-popular />
      <div class="card p24" role="radiogroup" aria-labelledby="titulo-versao">
        <h2 id="titulo-versao">Versão do Início</h2>
        <p class="small mut">A troca vale na hora e só neste computador. As quatro mostram as mesmas pendências; muda só a organização da tela.</p>
        <div class="grid-2">
          @for (v of versoes; track v.valor) {
            <button type="button" class="option" role="radio" [class.on]="testes.versaoInicio() === v.valor" [attr.aria-checked]="testes.versaoInicio() === v.valor" (click)="testes.usarVersaoInicio(v.valor)">
              <svg viewBox="0 0 160 96" aria-hidden="true">
                <rect class="folha" width="160" height="96" rx="3" />
                @switch (v.valor) {
                  @case ('lista') {
                    @for (y of [10, 30, 50, 70]; track y) { <rect class="marca" x="8" [attr.y]="y" width="12" height="12" /><rect class="linha" x="28" [attr.y]="y + 1" width="80" height="10" /><rect class="campo" x="122" [attr.y]="y" width="30" height="12" /> }
                  }
                  @case ('numeros') {
                    <rect class="quadro" x="8" y="8" width="144" height="32" />
                    @for (x of [16, 52, 88, 124]; track x) { <rect class="escuro" [attr.x]="x" y="17" width="20" height="14" /> }
                    @for (x of [8, 84]; track x) { @for (y of [50, 63, 76]; track y) { <rect class="linha" [attr.x]="x" [attr.y]="y" width="68" height="9" /> } }
                  }
                  @case ('assuntos') {
                    @for (x of [8, 59, 110]; track x) {
                      <rect class="escuro" [attr.x]="x" y="10" width="28" height="8" />
                      @for (y of [26, 39]; track y) { <rect class="linha" [attr.x]="x" [attr.y]="y" width="42" height="9" /> }
                      <rect class="campo" [attr.x]="x" y="56" width="42" height="12" />
                    }
                  }
                  @case ('cupom') {
                    <rect class="botao" x="8" y="8" width="68" height="34" />
                    @for (y of [49, 69]; track y) { @for (x of [8, 44]; track x) { <rect class="campo" [attr.x]="x" [attr.y]="y" width="32" height="15" /> } }
                    <rect class="quadro" x="86" y="8" width="66" height="80" /><rect class="escuro" x="92" y="14" width="34" height="8" />
                    @for (y of [30, 44, 58, 72]; track y) { <rect class="linha" x="92" [attr.y]="y" width="54" height="8" /> }
                  }
                }
              </svg>
              <span class="col g4"><span class="strong">{{ v.nome }} @if (testes.versaoInicio() === v.valor) { <span class="badge sm">Em uso</span> }</span>
                <span class="small mut">{{ v.texto }}</span><span class="small"><span class="strong">Bom para</span> {{ v.bomPara }}</span></span>
            </button>
          }
        </div>
      </div>
    </div>
  </div>
</div>`,
  styles: `
    .option { font: inherit; color: inherit; text-align: left; cursor: pointer; flex-direction: column; }
    .option:hover { border-color: var(--accent); }
    svg { width: 100%; max-width: 320px; align-self: center; }
    .folha { fill: var(--surface); stroke: var(--line-strong); }
    .campo { fill: var(--surface); stroke: var(--accent); stroke-width: 1.5; }
    .linha { fill: var(--line); }
    .quadro { fill: var(--surface); stroke: var(--ink); }
    .escuro { fill: var(--stamp); }
    .marca { fill: var(--corn); }
    .botao { fill: var(--accent); }
  `,
})
export class CfgTestes {
  protected readonly testes = inject(TestesService);
  protected readonly versoes = VERSOES_INICIO;
}
