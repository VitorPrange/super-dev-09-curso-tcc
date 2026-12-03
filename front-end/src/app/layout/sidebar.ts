import { Component, computed, inject } from '@angular/core';
import { rxResource, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { catchError, of, switchMap, timer } from 'rxjs';
import { InicioService } from '../core/acompanhamento';
import { AuthService } from '../core/auth';
import { SefazService } from '../core/sefaz';
import { Icon } from '../shared/icon';

/** Barra lateral fixa com os 7 itens do mapa de telas. */
@Component({
  selector: 'app-sidebar',
  imports: [RouterLink, RouterLinkActive, Icon],
  templateUrl: './sidebar.html',
  styleUrl: './sidebar.scss',
})
export class Sidebar {
  protected readonly auth = inject(AuthService);
  readonly usuario = toSignal(this.auth.eu().pipe(catchError(() => of(null))));
  readonly iniciais = computed(() => {
    const nome = this.usuario()?.nome || this.usuario()?.usuario || '';
    return nome.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join('') || '?';
  });

  private readonly sefaz = inject(SefazService);
  private readonly inicio = inject(InicioService);
  /** Caixa "Busca de XML": situação real da conexão (a cada 5 min, como o selo do topo). */
  readonly conexao = rxResource({
    stream: () => timer(0, 5 * 60_000).pipe(switchMap(() => this.sefaz.status().pipe(catchError(() => of(undefined))))),
  });
  /** Ponto em "Notas fiscais": há nota nova ou esperando ciência. */
  readonly notasPendentes = rxResource({
    stream: () => timer(0, 5 * 60_000).pipe(switchMap(() => this.inicio.avisos().pipe(catchError(() => of(undefined))))),
  });
  readonly temNotaPendente = computed(() =>
    (this.notasPendentes.value()?.itens ?? []).some((a) => a.tipo === 'NOTAS_NOVAS' || a.tipo === 'CIENCIA'),
  );
}
