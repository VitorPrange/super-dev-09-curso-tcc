import { Component, computed, inject, signal } from '@angular/core';
import { SistemaService } from '../core/sistema';
import { Icon } from '../shared/icon';

const CHAVE = 'pam-agro-versao-adiada';

/** Faixa no topo das telas: saiu versão nova, andamento da atualização ou falha. */
@Component({
  selector: 'app-aviso-atualizacao',
  imports: [Icon],
  styles: `
    .alert { margin: 16px 28px 0; align-items: center; }
    .alert .grow { flex: 1; }
  `,
  template: `
    @if (sistema.atualizando()) {
      <div class="alert" role="status"><app-icon name="info" /><span class="grow">{{ sistema.andamento() }}</span></div>
    } @else if (sistema.erro(); as e) {
      <div class="alert err" role="alert">
        <app-icon name="alert" /><span class="grow">{{ e }}</span>
        <button type="button" class="btn xs" (click)="sistema.erro.set(null)">Fechar</button>
      </div>
    } @else if (mostrar()) {
      <div class="alert" role="status">
        <app-icon name="info" />
        <span class="grow">Saiu a versão {{ sistema.novaVersao() }} do Pet Agro. Termine o que estiver fazendo antes: a tela vai recarregar.</span>
        <button type="button" class="btn xs" (click)="depois()">Agora não</button>
        <button type="button" class="btn xs primary" (click)="sistema.atualizar()">Atualizar agora</button>
      </div>
    }
  `,
})
export class AvisoAtualizacao {
  readonly sistema = inject(SistemaService);
  /** "Agora não" vale até fechar o navegador; em Configurações > Sistema o botão continua. */
  private readonly adiada = signal(sessionStorage.getItem(CHAVE));
  readonly mostrar = computed(() => {
    const nova = this.sistema.novaVersao();
    return nova !== null && nova !== this.adiada();
  });

  depois(): void {
    const nova = this.sistema.novaVersao();
    if (!nova) return;
    sessionStorage.setItem(CHAVE, nova);
    this.adiada.set(nova);
  }
}
