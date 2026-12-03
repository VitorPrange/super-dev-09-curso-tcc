import { DatePipe } from '@angular/common';
import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Icon } from '../shared/icon';
import { Sino } from './sino';

/** Barra superior: caminho da página, atalho de venda, selo de conexão (X5), data e sino (X4). */
@Component({
  selector: 'app-topbar',
  imports: [RouterLink, Icon, Sino, DatePipe],
  template: `
    <header class="top">
      <div class="crumb">{{ crumb() }}</div>
      <div class="row g16">
        <a class="btn sm" routerLink="/venda"><app-icon name="scan" [size]="16" />Venda rápida</a>
        <a class="badge" routerLink="/configuracoes/sefaz" title="Conexão com a SEFAZ">XML conectado</a>
        <span class="mut small">{{ hoje | date: "d 'de' MMMM 'de' y" }}</span>
        <app-sino />
      </div>
    </header>
  `,
  styles: `
    .top { height: 72px; background: var(--surface); border-bottom: 1px solid var(--line); display: flex; align-items: center; justify-content: space-between; padding: 0 32px; position: sticky; top: 0; z-index: 20; }
    .crumb { color: var(--muted); font-size: 14px; font-weight: 600; }
  `,
})
export class Topbar {
  readonly crumb = input('');
  protected readonly hoje = new Date();
}
