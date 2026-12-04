import { Location } from '@angular/common';
import { Component, effect, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { of } from 'rxjs';
import { mensagemDeErro } from '../../core/api';
import { AuthService } from '../../core/auth';
import { Icon } from '../../shared/icon';

const INTRO = `
  <section class="intro">
    <div class="row g16">
      <span class="mark"><app-icon name="sprout" [size]="30" [stroke]="1.7" /></span>
      <div><div class="name">PAM Agro</div><div class="soft small">Seu estoque, mais simples.</div></div>
    </div>
    <div class="col g24">
      <h1 class="big">Esqueceu<br />a senha?</h1>
      <p class="soft lead">Mandamos um link para o e-mail da sua conta. Ele vale por 1 hora e só pode ser usado uma vez.</p>
    </div>
    <p class="soft small">Sistema interno · uso exclusivo da loja</p>
  </section>`;

/** "Esqueci minha senha": pede o link por e-mail. */
@Component({
  selector: 'app-esqueci-senha',
  imports: [ReactiveFormsModule, RouterLink, Icon],
  styleUrl: './login.scss',
  template: `
<div class="login">${INTRO}
  <section class="form-area">
    <form class="card form" [formGroup]="form" (ngSubmit)="pedir()" novalidate>
      <div class="col g6"><h1>Esqueci minha senha</h1><p class="mut">Informe o e-mail da sua conta.</p></div>
      @if (mensagem(); as m) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div> }
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      <div class="field"><label for="e-email">E-mail</label><div class="input"><app-icon name="mail" class="mut" /><input id="e-email" type="email" formControlName="email" autocomplete="email" /></div></div>
      <button class="btn primary block" type="submit" [disabled]="enviando()">{{ enviando() ? 'Enviando…' : mensagem() ? 'Mandar de novo' : 'Mandar link' }}</button>
      <p class="small mut center"><a routerLink="/login">Voltar para o Entrar</a> · <a routerLink="/cadastro">Criar conta</a></p>
    </form>
  </section>
</div>`,
})
export class EsqueciSenha {
  private readonly auth = inject(AuthService);
  readonly form = inject(NonNullableFormBuilder).group({ email: ['', [Validators.required, Validators.email]] });
  readonly mensagem = signal<string | null>(null);
  readonly erro = signal<string | null>(null);
  readonly enviando = signal(false);

  pedir(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return this.erro.set('Informe um e-mail válido.');
    }
    this.enviando.set(true);
    this.erro.set(null);
    this.auth.esqueciSenha(this.form.getRawValue().email.trim()).subscribe({
      next: (m) => {
        this.enviando.set(false);
        this.mensagem.set(m);
      },
      error: (e) => {
        this.enviando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}

/** Link do e-mail (/redefinir-senha?token=…): confere o link e pede a senha nova. */
@Component({
  selector: 'app-redefinir-senha',
  imports: [ReactiveFormsModule, RouterLink, Icon],
  styleUrl: './login.scss',
  template: `
<div class="login">${INTRO}
  <section class="form-area">
    <div class="card form">
      @if (feito(); as m) {
        <div class="col g6"><h1>Senha trocada</h1></div>
        <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div>
        <a class="btn primary block" routerLink="/login">Entrar</a>
      } @else if (link.isLoading()) {
        <p class="mut" role="status">Conferindo o link…</p>
      } @else if (!link.value()?.valido) {
        <div class="col g6"><h1>Link inválido ou vencido</h1><p class="mut">O link vale por 1 hora e uma vez só. Pedir um link novo invalida os anteriores.</p></div>
        <a class="btn primary block" routerLink="/esqueci-senha">Pedir um link novo</a>
        <p class="small mut center"><a routerLink="/login">Voltar para o Entrar</a></p>
      } @else {
        <form class="col g20" [formGroup]="form" (ngSubmit)="salvar()" novalidate>
          <div class="col g6"><h1>Criar senha nova</h1><p class="mut">Conta: <span class="strong">{{ link.value()?.usuario }}</span></p></div>
          @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
          <div class="field"><label for="n-senha">Senha nova (mín. 8 caracteres)</label><div class="input"><app-icon name="lock" class="mut" /><input id="n-senha" type="password" formControlName="senha" autocomplete="new-password" /></div></div>
          <div class="field"><label for="n-repetir">Repita a senha nova</label><div class="input"><app-icon name="lock" class="mut" /><input id="n-repetir" type="password" formControlName="repetir" autocomplete="new-password" /></div></div>
          <button class="btn primary block" type="submit" [disabled]="enviando()">{{ enviando() ? 'Salvando…' : 'Salvar senha nova' }}</button>
        </form>
      }
    </div>
  </section>
</div>`,
})
export class RedefinirSenha {
  private readonly auth = inject(AuthService);
  private readonly location = inject(Location);
  /** `?token=` do link (withComponentInputBinding liga query params a inputs). */
  readonly token = input<string>('');
  readonly link = rxResource({
    params: () => this.token(),
    stream: ({ params }) => (params ? this.auth.conferirLink(params) : of({ valido: false, usuario: null })),
  });
  readonly form = inject(NonNullableFormBuilder).group({
    senha: ['', [Validators.required, Validators.minLength(8)]],
    repetir: ['', Validators.required],
  });
  readonly erro = signal<string | null>(null);
  readonly enviando = signal(false);
  readonly feito = signal<string | null>(null);

  constructor() {
    // Sem o token na barra de endereço depois de lido: não fica no histórico nem em print da tela.
    effect(() => {
      if (this.token()) this.location.replaceState('/redefinir-senha');
    });
  }

  salvar(): void {
    const { senha, repetir } = this.form.getRawValue();
    if (this.form.invalid) return this.erro.set('A senha nova precisa de pelo menos 8 caracteres.');
    if (senha !== repetir) return this.erro.set('As duas senhas não conferem.');
    this.enviando.set(true);
    this.erro.set(null);
    this.auth.redefinirSenha(this.token(), senha).subscribe({
      next: (m) => this.feito.set(m),
      error: (e) => {
        this.enviando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
