import { Component, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { AuthService } from '../../core/auth';
import { CodigoRecuperacao } from '../../shared/codigo-recuperacao';
import { Icon } from '../../shared/icon';

/** "Esqueci minha senha": usuário + código de recuperação (do cadastro) + senha nova. */
@Component({
  selector: 'app-recuperar',
  imports: [ReactiveFormsModule, RouterLink, Icon, CodigoRecuperacao],
  styleUrl: './login.scss',
  template: `
<div class="login">
  <section class="intro">
    <div class="row g16">
      <span class="mark"><app-icon name="sprout" [size]="30" [stroke]="1.7" /></span>
      <div><div class="name">PAM Agro</div><div class="soft small">Seu estoque, mais simples.</div></div>
    </div>
    <div class="col g24">
      <h1 class="big">Esqueceu<br />a senha?</h1>
      <p class="soft lead">Use o código de recuperação que apareceu quando a conta foi criada (16 letras e números, em 4 grupos). Depois de usado, ele é trocado por um novo.</p>
    </div>
    <p class="soft small">Sistema interno · uso exclusivo da loja</p>
  </section>

  <section class="form-area">
    @if (codigoNovo(); as c) {
      <div class="card form">
        <div class="col g6"><h1>Senha trocada</h1><p class="mut">O código antigo não vale mais. Este é o novo:</p></div>
        <app-codigo-recuperacao [codigo]="c" />
        <a class="btn primary block" routerLink="/login">Entrar com a senha nova</a>
      </div>
    } @else {
      <form class="card form" [formGroup]="form" (ngSubmit)="recuperar()" novalidate>
        <div class="col g6"><h1>Redefinir senha</h1><p class="mut">Sem o código? Quem cuida do servidor troca a senha pelo script <code>criar_usuario</code> do back-end.</p></div>
        @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" />{{ e }}</div> }
        <div class="field"><label for="r-usuario">E-mail ou usuário</label><div class="input"><app-icon name="mail" class="mut" /><input id="r-usuario" formControlName="usuario" autocomplete="username" /></div></div>
        <div class="field"><label for="r-codigo">Código de recuperação</label><div class="input"><app-icon name="shield" class="mut" /><input id="r-codigo" formControlName="codigo" autocomplete="one-time-code" placeholder="XXXX-XXXX-XXXX-XXXX" maxlength="40" /></div></div>
        <div class="field"><label for="r-senha">Senha nova (mín. 8 caracteres)</label><div class="input"><app-icon name="lock" class="mut" /><input id="r-senha" type="password" formControlName="senha" autocomplete="new-password" /></div></div>
        <div class="field"><label for="r-repetir">Repita a senha nova</label><div class="input"><app-icon name="lock" class="mut" /><input id="r-repetir" type="password" formControlName="repetir" autocomplete="new-password" /></div></div>
        <button class="btn primary block" type="submit" [disabled]="enviando()">{{ enviando() ? 'Conferindo…' : 'Trocar a senha' }}</button>
        <p class="small mut"><a routerLink="/login">Voltar para o Entrar</a></p>
      </form>
    }
  </section>
</div>`,
})
export class Recuperar {
  private readonly auth = inject(AuthService);

  readonly form = inject(NonNullableFormBuilder).group({
    usuario: ['', Validators.required],
    codigo: ['', Validators.required],
    senha: ['', [Validators.required, Validators.minLength(8)]],
    repetir: ['', Validators.required],
  });
  readonly erro = signal<string | null>(null);
  readonly enviando = signal(false);
  readonly codigoNovo = signal<string | null>(null);

  recuperar(): void {
    const v = this.form.getRawValue();
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return this.erro.set(this.form.controls.senha.hasError('minlength') ? 'A senha nova precisa de pelo menos 8 caracteres.' : 'Preencha todos os campos.');
    }
    if (v.senha !== v.repetir) return this.erro.set('As duas senhas não conferem.');
    this.enviando.set(true);
    this.erro.set(null);
    this.auth.recuperar(v.usuario.trim(), v.codigo, v.senha).subscribe({
      next: (c) => this.codigoNovo.set(c),
      error: (e) => {
        this.enviando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
