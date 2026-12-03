import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { catchError, of } from 'rxjs';
import { AuthService } from '../core/auth';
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
}
