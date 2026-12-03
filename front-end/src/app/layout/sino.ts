import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { Aviso, InicioService } from '../core/acompanhamento';
import { Icon } from '../shared/icon';

/** X4 — Sino do topo: avisos calculados no banco, contador de não lidos e "marcar como lidos". */
@Component({
  selector: 'app-sino',
  imports: [Icon, DatePipe],
  template: `
    <button type="button" class="bell" [attr.aria-expanded]="aberto()" aria-haspopup="true"
      [attr.aria-label]="'Avisos' + (naoLidos() ? ', ' + naoLidos() + ' não lidos' : '')" (click)="alternar()">
      <app-icon name="bell" [size]="22" [stroke]="1.6" />
      @if (naoLidos()) { <span class="count">{{ naoLidos() }}</span> }
    </button>
    @if (aberto()) {
      <button type="button" class="fundo" aria-label="Fechar avisos" (click)="aberto.set(false)"></button>
      <div class="popover pop" role="dialog" aria-label="Avisos">
        <div class="row sb" style="padding:16px 18px;border-bottom:1px solid var(--line)">
          <h3>Avisos @if (naoLidos()) { <span class="badge red sm">{{ naoLidos() }} novo(s)</span> }</h3>
          @if (naoLidos()) { <button type="button" class="small acc link" (click)="marcarLidos()">Marcar todos como lidos</button> }
        </div>
        <div class="col g4" style="padding:8px">
          @for (a of avisos.value()?.itens ?? []; track a.tipo) {
            <button type="button" class="item" (click)="abrir(a)">
              <span class="dot" [class.amb]="a.nivel === 'aviso'" [class.red]="a.nivel === 'erro'" [class.neu]="a.lido"></span>
              <span class="grow col" [class.mut]="a.lido" style="text-align:left"><span>{{ a.titulo }}</span><span class="small mut">{{ a.texto }}@if (a.em && a.tipo === 'NOTAS_NOVAS') { · {{ a.em | date: "dd/MM HH:mm" }} }</span></span>
            </button>
          } @empty {
            <p class="mut" style="padding:12px">Nenhum aviso. Tudo em dia.</p>
          }
        </div>
        <button type="button" class="row link ver" (click)="irPara('/notas')">Ver todas as notas</button>
      </div>
    }
  `,
  styles: `
    :host { position: relative; display: inline-flex; }
    .bell { position: relative; color: var(--muted); display: inline-flex; background: none; border: 0; cursor: pointer; padding: 0; }
    .count { position: absolute; top: -6px; right: -8px; background: var(--danger); color: var(--surface); font-size: 11px; font-weight: 600; line-height: 16px; min-width: 16px; text-align: center; border-radius: 3px; padding: 0 4px; }
    .fundo { position: fixed; inset: 0; background: transparent; border: 0; z-index: 59; cursor: default; }
    .pop { position: fixed; top: 66px; right: 28px; width: 400px; padding: 0; z-index: 60; }
    .item { width: 100%; background: none; border: 0; font: inherit; cursor: pointer; }
    .link { background: none; border: 0; font: inherit; cursor: pointer; }
    .ver { justify-content: center; padding: 14px; border-top: 1px solid var(--line); color: var(--accent); width: 100%; }
  `,
})
export class Sino {
  private readonly api = inject(InicioService);
  private readonly router = inject(Router);
  readonly aberto = signal(false);
  readonly avisos = rxResource({ stream: () => this.api.avisos() });
  readonly naoLidos = computed(() => this.avisos.value()?.nao_lidos ?? 0);

  alternar(): void {
    if (!this.aberto()) this.avisos.reload();
    this.aberto.update((v) => !v);
  }

  marcarLidos(): void {
    this.api.marcarLidos().subscribe((a) => this.avisos.set(a));
  }

  abrir(a: Aviso): void {
    this.irPara(a.link);
  }

  irPara(url: string): void {
    this.aberto.set(false);
    this.router.navigateByUrl(url);
  }
}
