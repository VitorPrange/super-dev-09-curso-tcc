import { HttpClient } from '@angular/common/http';
import { Component, computed, effect, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { forkJoin } from 'rxjs';
import { API_URL, mensagemDeErro } from '../../core/api';
import { AuthService } from '../../core/auth';
import { formatarCnpj } from '../../core/financeiro';
import { CodigoRecuperacao } from '../../shared/codigo-recuperacao';
import { Icon } from '../../shared/icon';
import { ConfigNav } from './config-nav';

interface Loja {
  nome_loja: string;
  cnpj_loja: string | null;
  contato_loja: string | null;
  endereco_loja: string | null;
  tem_logo: boolean;
}

/** C1 — Loja e conta. */
@Component({
  selector: 'app-cfg-loja',
  imports: [Icon, ConfigNav, CodigoRecuperacao],
  styles: `.logo { object-fit: contain; border: 1px solid var(--line); border-radius: var(--r); background: var(--surface); } .lbl { font-weight: 600; }`,
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Configurações</h1><p>Ajuste o PAM ao jeito da sua loja.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    <div class="cfg-body">
      @if (mensagem(); as m) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div> }
      @if (erro(); as e) { <div class="alert warn" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      <div class="card p24">
        <h2>Dados da loja</h2>
        <p class="small mut">Aparecem nas etiquetas impressas. O CNPJ confere o destinatário das notas importadas.</p>
        <div class="field"><label for="l-nome">Nome da loja</label><div class="input"><input id="l-nome" maxlength="120" [value]="nomeLoja()" (input)="nomeLoja.set($any($event.target).value)" /></div></div>
        <div class="grid-2">
          <div class="field"><label for="l-cnpj">CNPJ</label><div class="input"><input id="l-cnpj" inputmode="numeric" maxlength="18" placeholder="00.000.000/0000-00" [value]="cnpj()" (input)="cnpj.set($any($event.target).value)" /></div>
            @if (sefazCnpj()) { <span class="hint">No certificado digital: {{ sefazCnpj() }}</span> }</div>
          <div class="field"><label for="l-contato">Telefone / WhatsApp</label><div class="input"><input id="l-contato" maxlength="120" [value]="contato()" (input)="contato.set($any($event.target).value)" /></div></div>
        </div>
        <div class="field"><label for="l-end">Endereço</label><div class="input"><input id="l-end" maxlength="255" placeholder="Rua, número, bairro, cidade/UF" [value]="endereco()" (input)="endereco.set($any($event.target).value)" /></div></div>
        <div class="field"><span class="lbl" id="lbl-logo">Logomarca</span>
          <div class="row">
            @if (loja.value()?.tem_logo) { <img class="logo" [src]="logoUrl()" alt="Logomarca atual da loja" width="120" height="60" /> }
            <label class="btn sm"><app-icon name="upload" [size]="15" />{{ loja.value()?.tem_logo ? 'Trocar imagem' : 'Enviar imagem' }}
              <input #logo type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" aria-labelledby="lbl-logo" (change)="enviarLogo(logo)" /></label>
            @if (loja.value()?.tem_logo) { <button type="button" class="btn sm ghost" (click)="removerLogo()">Remover</button> }
          </div>
          <span class="hint">PNG, JPG ou WebP, até 1 MB. Sai nas etiquetas.</span></div>
      </div>
      <div class="card p24">
        <h2>Sua conta</h2>
        <div class="grid-2">
          <div class="field"><label for="u-nome">Nome</label><div class="input"><input id="u-nome" maxlength="120" [value]="nome()" (input)="nome.set($any($event.target).value)" /></div></div>
          <div class="field"><label for="u-email">E-mail</label><div class="input"><input id="u-email" type="email" maxlength="120" [value]="email()" (input)="email.set($any($event.target).value)" /></div><span class="hint">Também serve para entrar.</span></div>
        </div>
        @if (!trocando()) {
          <div class="row sb inner"><div class="col g4"><span class="strong">Senha</span><span class="small mut">Usuário de entrada: {{ usuario.value()?.usuario }}</span></div>
            <button type="button" class="btn sm" (click)="trocando.set(true)">Trocar senha</button></div>
        } @else {
          <form class="inner col g8" (submit)="$event.preventDefault(); trocarSenha(atual, nova, repete)">
            <div class="grid-2">
              <div class="field"><label for="s-atual">Senha atual</label><div class="input"><input #atual id="s-atual" type="password" autocomplete="current-password" /></div></div>
              <div class="field"><label for="s-nova">Senha nova (mín. 8)</label><div class="input"><input #nova id="s-nova" type="password" autocomplete="new-password" minlength="8" /></div></div>
            </div>
            <div class="field"><label for="s-rep">Repita a senha nova</label><div class="input"><input #repete id="s-rep" type="password" autocomplete="new-password" /></div></div>
            <div class="row end"><button type="button" class="btn" (click)="trocando.set(false)">Cancelar</button><button type="submit" class="btn primary">Trocar senha</button></div>
          </form>
        }
        <div class="inner col g8">
          <div class="row sb"><div class="col g4"><span class="strong">Código de recuperação</span>
            <span class="small mut">{{ usuario.value()?.tem_codigo_recuperacao ? 'Existe um código. Gere outro se perdeu o papel; o anterior deixa de valer.' : 'Sem código: se esquecer a senha, só pelo script do servidor. Gere um agora.' }}</span></div>
            @if (!gerandoCodigo() && !codigoNovo()) { <button type="button" class="btn sm" (click)="gerandoCodigo.set(true)">Gerar novo código</button> }</div>
          @if (gerandoCodigo()) {
            <form class="row" (submit)="$event.preventDefault(); gerarCodigo(senhaCod)">
              <label class="input grow"><span class="sr-only">Senha atual</span><input #senhaCod type="password" autocomplete="current-password" placeholder="Confirme com a senha atual" /></label>
              <button type="submit" class="btn sm primary">Gerar</button><button type="button" class="btn sm" (click)="gerandoCodigo.set(false)">Cancelar</button>
            </form>
          }
          @if (codigoNovo(); as c) {
            <app-codigo-recuperacao [codigo]="c" />
            <div class="row end"><button type="button" class="btn sm primary" (click)="codigoNovo.set(null)">Já anotei</button></div>
          }
        </div>
      </div>
      <div class="save-bar"><button type="button" class="btn" (click)="descartar()">Descartar</button>
        <button type="button" class="btn primary" [disabled]="salvando()" (click)="salvar()">Salvar alterações</button></div>
    </div>
  </div>
</div>`,
})
export class CfgLoja {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);

  readonly loja = rxResource({ stream: () => this.http.get<Loja>(`${API_URL}/config/loja`) });
  readonly usuario = rxResource({ stream: () => this.auth.eu() });
  readonly sefaz = rxResource({ stream: () => this.http.get<{ certificado_cnpj: string | null }>(`${API_URL}/sefaz/status`) });

  readonly nomeLoja = signal('');
  readonly cnpj = signal('');
  readonly contato = signal('');
  readonly endereco = signal('');
  readonly versaoLogo = signal(0);
  readonly logoUrl = computed(() => `${API_URL}/config/logo?v=${this.versaoLogo()}`);
  readonly gerandoCodigo = signal(false);
  readonly codigoNovo = signal<string | null>(null);
  readonly nome = signal('');
  readonly email = signal('');
  readonly salvando = signal(false);
  readonly trocando = signal(false);
  readonly mensagem = signal<string | null>(null);
  readonly erro = signal<string | null>(null);

  constructor() {
    effect(() => this.preencherLoja(this.loja.value()));
    effect(() => {
      const u = this.usuario.value();
      if (u) {
        this.nome.set(u.nome);
        this.email.set(u.email ?? '');
      }
    });
  }

  sefazCnpj(): string | null {
    const c = this.sefaz.value()?.certificado_cnpj;
    return c ? formatarCnpj(c) : null;
  }

  private preencherLoja(l: Loja | undefined): void {
    if (!l) return;
    this.nomeLoja.set(l.nome_loja);
    this.cnpj.set(l.cnpj_loja ? formatarCnpj(l.cnpj_loja) : '');
    this.contato.set(l.contato_loja ?? '');
    this.endereco.set(l.endereco_loja ?? '');
  }

  enviarLogo(campo: HTMLInputElement): void {
    const arquivo = campo.files?.[0];
    if (!arquivo) return;
    const form = new FormData();
    form.append('arquivo', arquivo);
    this.erro.set(null);
    this.http.post<Loja>(`${API_URL}/config/logo`, form).subscribe({
      next: (l) => {
        campo.value = '';
        this.loja.set(l);
        this.versaoLogo.update((v) => v + 1);
        this.mensagem.set('Logomarca enviada.');
      },
      error: (e) => {
        campo.value = '';
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  removerLogo(): void {
    this.http.delete<Loja>(`${API_URL}/config/logo`).subscribe({
      next: (l) => {
        this.loja.set(l);
        this.mensagem.set('Logomarca removida.');
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  gerarCodigo(senha: HTMLInputElement): void {
    this.erro.set(null);
    this.auth.novoCodigo(senha.value).subscribe({
      next: (c) => {
        senha.value = '';
        this.gerandoCodigo.set(false);
        this.codigoNovo.set(c);
        this.usuario.reload();
      },
      error: (e) => {
        senha.value = '';
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  descartar(): void {
    this.preencherLoja(this.loja.value());
    const u = this.usuario.value();
    this.nome.set(u?.nome ?? '');
    this.email.set(u?.email ?? '');
    this.erro.set(null);
  }

  salvar(): void {
    const cnpj = this.cnpj().replace(/\D/g, '');
    if (cnpj && cnpj.length !== 14) return this.erro.set('O CNPJ tem 14 dígitos.');
    if (!this.nome().trim()) return this.erro.set('Informe o seu nome.');
    this.salvando.set(true);
    this.erro.set(null);
    this.mensagem.set(null);
    forkJoin([
      this.http.put<Loja>(`${API_URL}/config/loja`, { nome_loja: this.nomeLoja().trim(), cnpj_loja: cnpj || null, contato_loja: this.contato().trim() || null, endereco_loja: this.endereco().trim() || null }),
      this.auth.alterarPerfil(this.nome().trim(), this.email().trim() || null),
    ]).subscribe({
      next: ([l, u]) => {
        this.salvando.set(false);
        this.loja.set(l);
        this.usuario.set(u);
        this.mensagem.set('Alterações salvas.');
      },
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  trocarSenha(atual: HTMLInputElement, nova: HTMLInputElement, repete: HTMLInputElement): void {
    if (nova.value.length < 8) return this.erro.set('A senha nova precisa de pelo menos 8 caracteres.');
    if (nova.value !== repete.value) return this.erro.set('As duas senhas novas não conferem.');
    this.erro.set(null);
    this.auth.trocarSenha(atual.value, nova.value).subscribe({
      next: () => {
        atual.value = nova.value = repete.value = '';
        this.trocando.set(false);
        this.mensagem.set('Senha trocada.');
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }
}
