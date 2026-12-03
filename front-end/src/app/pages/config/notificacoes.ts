import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, linkedSignal, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { API_URL, mensagemDeErro } from '../../core/api';
import { Icon } from '../../shared/icon';
import { ConfigNav } from './config-nav';

interface Aviso { tipo: string; nome: string; ligado: boolean }

/** C6 — Preferências de notificação: quais avisos aparecem no sino (X4). */
@Component({
  selector: 'app-cfg-notificacoes',
  imports: [ConfigNav, Icon],
  styles: `button.toggle { border: 0; cursor: pointer; }`,
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Configurações</h1><p>Ajuste o PAM ao jeito da sua loja.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    <div class="cfg-body">
      @if (mensagem(); as m) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div> }
      @if (erro(); as e) { <div class="alert warn" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      <div class="card p24">
        <h2>Avisos no sino</h2>
        <p class="small mut">Desligar um aviso só tira ele do sino. A informação continua nas telas (Notas, Produtos, Financeiro).</p>
        <table class="table">
          <thead><tr><th>Aviso</th><th class="c">No sino</th></tr></thead>
          <tbody>
            @for (a of avisos(); track a.tipo) {
              <tr><td [id]="'av-' + a.tipo">{{ a.nome }}</td>
                <td class="c"><button type="button" role="switch" class="toggle" [class.on]="a.ligado" [attr.aria-checked]="a.ligado" [attr.aria-label]="a.nome" (click)="alternar(a.tipo)"></button></td></tr>
            }
          </tbody>
        </table>
        <div class="alert"><app-icon name="info" /><span>Aviso por e-mail não existe: o PAM não tem servidor de e-mail configurado (dúvida 77).</span></div>
      </div>
      <div class="save-bar"><button type="button" class="btn" [disabled]="!alterado()" (click)="avisos.set(dados.value()?.avisos ?? [])">Descartar</button>
        <button type="button" class="btn primary" [disabled]="!alterado() || salvando()" (click)="salvar()">Salvar</button></div>
    </div>
  </div>
</div>`,
})
export class CfgNotificacoes {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/config/notificacoes`;

  readonly dados = rxResource({ stream: () => this.http.get<{ avisos: Aviso[] }>(this.url) });
  readonly avisos = linkedSignal(() => this.dados.value()?.avisos ?? []);
  readonly alterado = computed(() => {
    const salvo = this.dados.value()?.avisos ?? [];
    return this.avisos().some((a, i) => a.ligado !== salvo[i]?.ligado);
  });
  readonly salvando = signal(false);
  readonly mensagem = signal<string | null>(null);
  readonly erro = signal<string | null>(null);

  alternar(tipo: string): void {
    this.avisos.update((lista) => lista.map((a) => (a.tipo === tipo ? { ...a, ligado: !a.ligado } : a)));
  }

  salvar(): void {
    this.salvando.set(true);
    this.erro.set(null);
    this.mensagem.set(null);
    const desligados = this.avisos().filter((a) => !a.ligado).map((a) => a.tipo);
    this.http.put<{ avisos: Aviso[] }>(this.url, { desligados }).subscribe({
      next: (d) => {
        this.salvando.set(false);
        this.dados.set(d);
        this.mensagem.set('Preferências salvas. O sino já segue as novas escolhas.');
      },
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
