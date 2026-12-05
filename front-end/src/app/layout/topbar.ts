import { DatePipe } from '@angular/common';
import { Component, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { catchError, of, switchMap, timer } from 'rxjs';
import { SefazService, classeSelo } from '../core/sefaz';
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
        @if (selo.value(); as s) {
          <a class="badge {{ classe(s.selo) }}" routerLink="/configuracoes/sefaz" title="Conexão com a SEFAZ">
            @if (s.selo === 'AGUARDANDO') { <app-icon name="clock" [size]="13" /> } @else if (s.selo === 'CERTIFICADO_INVALIDO') { <app-icon name="alert" [size]="13" /> } @else if (s.selo === 'SEM_CONEXAO') { <app-icon name="refresh" [size]="13" /> }
            {{ s.selo_texto }}</a>
        }
        <span class="mut small">{{ hoje | date: "d 'de' MMMM 'de' y" }}</span>
        <app-sino />
      </div>
    </header>
  `,
  styles: `
    .top { height: 64px; background: color-mix(in oklab, var(--paper) 88%, transparent); backdrop-filter: blur(8px); border-bottom: 1px solid var(--line); display: flex; align-items: center; justify-content: space-between; padding: 0 32px; position: sticky; top: 0; z-index: 20; }
    .crumb { color: var(--muted); font-size: 14px; font-weight: 500; }
  `,
})
export class Topbar {
  readonly crumb = input('');
  protected readonly hoje = new Date();
  protected readonly classe = classeSelo;
  private readonly sefaz = inject(SefazService);

  /** Selo X5: atualiza a cada 5 minutos; se a API cair, o selo some. */
  readonly selo = rxResource({
    stream: () => timer(0, 5 * 60_000).pipe(switchMap(() => this.sefaz.status().pipe(catchError(() => of(undefined))))),
  });
}
