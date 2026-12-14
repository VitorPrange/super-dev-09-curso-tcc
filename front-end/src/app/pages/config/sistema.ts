import { DatePipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';
import { mensagemDeErro } from '../../core/api';
import { Sistema, SistemaService } from '../../core/sistema';
import { Icon } from '../../shared/icon';
import { ConfigNav } from './config-nav';

/** Configurações > Sistema: versão, atualização e backup do programa instalado. */
@Component({
  selector: 'app-cfg-sistema',
  imports: [ConfigNav, Icon, DatePipe],
  styles: `
    .novidades { white-space: pre-line; }
    .pasta { overflow-wrap: anywhere; }
  `,
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Sistema</h1><p>Versão do Pet Agro, atualizações e backup dos dados da loja.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    <div class="cfg-body">
      @if (mensagem(); as m) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div> }
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      @if (dados.error()) { <div class="alert err" role="alert"><app-icon name="alert" /><span>Não consegui carregar. Recarregue a página.</span></div> }
      @if (dados.hasValue()) {
        @let s = dados.value();
        <div class="card p24">
          <h2>Versão</h2>
          @if (!s.instalado) {
            <p>Computador de desenvolvimento. Atualização e backup automáticos só funcionam no Pet Agro instalado.</p>
          } @else {
            <p>Este computador está com a versão <strong>{{ s.versao }}</strong>.</p>
            @if (s.atualizacao.ultimo_resultado; as r) {
              @if (!r.ok) { <div class="alert err"><app-icon name="alert" /><span>{{ r.mensagem }}</span></div> }
            }
            @if (s.atualizacao.nova_versao; as nova) {
              <p>Saiu a versão <strong>{{ nova }}</strong>. O Pet Agro faz um backup antes de atualizar.</p>
              @if (s.atualizacao.novidades) { <p class="small mut novidades">{{ s.atualizacao.novidades }}</p> }
              <div><button type="button" class="btn primary" [disabled]="sistema.atualizando()" (click)="sistema.atualizar()">Atualizar agora</button></div>
            } @else {
              @if (s.atualizacao.verificado_em; as em) { <p class="small mut">Última consulta: {{ em | date: "dd/MM/yyyy 'às' HH:mm" }}. Nenhuma versão nova.</p> }
              <div><button type="button" class="btn" [disabled]="ocupado()" (click)="verificar()">Procurar atualização</button></div>
            }
          }
        </div>
        <div class="card p24">
          <h2>Backup</h2>
          @if (s.backup.erro; as e) { <div class="alert err"><app-icon name="alert" /><span>O último backup falhou. {{ e }}</span></div> }
          <p>
            @if (s.backup.ultimo_em; as em) { Último backup: <strong>{{ em | date: "dd/MM/yyyy 'às' HH:mm" }}</strong>. {{ s.backup.quantidade }} guardado(s). }
            @else { Nenhum backup feito ainda. }
          </p>
          <p class="small mut pasta">Ficam em {{ s.backup.pasta }}</p>
          <div class="alert warn"><app-icon name="alert" /><span>Os backups ficam neste computador. De vez em quando, copie essa pasta para um pen drive: se o computador estragar ou for roubado, é ela que salva os dados.</span></div>
          <div><button type="button" class="btn" [disabled]="ocupado()" (click)="backup()">Fazer backup agora</button></div>
        </div>
      }
    </div>
  </div>
</div>`,
})
export class CfgSistema {
  readonly sistema = inject(SistemaService);
  readonly dados = rxResource({ stream: () => this.sistema.ver() });
  readonly ocupado = signal(false);
  readonly mensagem = signal<string | null>(null);
  readonly erro = signal<string | null>(null);

  verificar(): void {
    this.executar(this.sistema.verificar(), (s) => (s.atualizacao.nova_versao ? null : 'O Pet Agro já está na versão mais nova.'));
  }

  backup(): void {
    this.executar(this.sistema.fazerBackup(), () => 'Backup feito.');
  }

  private executar(chamada: Observable<Sistema>, sucesso: (s: Sistema) => string | null): void {
    this.ocupado.set(true);
    this.erro.set(null);
    this.mensagem.set(null);
    chamada.subscribe({
      next: (s) => {
        this.ocupado.set(false);
        this.dados.set(s);
        this.mensagem.set(sucesso(s));
      },
      error: (e) => {
        this.ocupado.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
