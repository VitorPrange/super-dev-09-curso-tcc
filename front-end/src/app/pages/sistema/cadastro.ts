import { Component, inject, signal } from '@angular/core';
import { AbstractControl, NonNullableFormBuilder, ReactiveFormsModule, ValidationErrors, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { AuthService } from '../../core/auth';
import { Icon } from '../../shared/icon';

function senhasIguais(grupo: AbstractControl): ValidationErrors | null {
  const { senha, repetir } = grupo.value as { senha: string; repetir: string };
  return senha && repetir && senha !== repetir ? { diferentes: true } : null;
}

/** Criar conta. Sempre disponível, a partir do link "Criar conta" do Entrar. */
@Component({
  selector: 'app-cadastro',
  imports: [ReactiveFormsModule, RouterLink, Icon],
  styleUrl: './login.scss',
  template: `
<div class="login">
  <section class="intro">
    <div class="row g16">
      <span class="mark"><app-icon name="sprout" [size]="30" [stroke]="1.7" /></span>
      <div><div class="name">PAM Agro</div><div class="soft small">Seu estoque, mais simples.</div></div>
    </div>
    <div class="col g24">
      <h1 class="big">Crie sua conta.</h1>
      <p class="soft lead">Com a conta criada você já entra no PAM. Os dados da loja, a margem e as categorias ficam em Configurações.</p>
    </div>
    <p class="soft small">Sistema interno · uso exclusivo da loja</p>
  </section>

  <section class="form-area">
    <form class="card form" [formGroup]="form" (ngSubmit)="cadastrar()" novalidate>
      <div class="col g6"><h1>Criar conta</h1><p class="mut">Todos os campos são obrigatórios.</p></div>
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }

      <div class="field"><label for="c-nome">Nome</label><div class="input"><input id="c-nome" formControlName="nome" autocomplete="name" maxlength="120" /></div></div>
      <div class="field"><label for="c-email">E-mail</label><div class="input"><app-icon name="mail" class="mut" /><input id="c-email" type="email" formControlName="email" autocomplete="email" maxlength="120" aria-describedby="c-email-dica" /></div>
        <span class="hint" id="c-email-dica">Serve para entrar e para receber o link se esquecer a senha.</span></div>
      <div class="field"><label for="c-usuario">Usuário</label><div class="input"><input id="c-usuario" formControlName="usuario" autocomplete="username" maxlength="60" aria-describedby="c-usuario-dica" /></div>
        <span class="hint" id="c-usuario-dica">De 3 a 60 caracteres, sem espaço: letras sem acento, números e os sinais . - _</span></div>
      <div class="field"><label for="c-senha">Senha (mín. 8 caracteres)</label><div class="input"><app-icon name="lock" class="mut" /><input id="c-senha" [type]="mostrarSenha() ? 'text' : 'password'" formControlName="senha" autocomplete="new-password" />
        <button type="button" class="acc small linkbtn" (click)="mostrarSenha.set(!mostrarSenha())" [attr.aria-pressed]="mostrarSenha()">{{ mostrarSenha() ? 'Ocultar' : 'Mostrar' }}</button></div></div>
      <div class="field" [class.err]="form.hasError('diferentes')"><label for="c-repetir">Repita a senha</label><div class="input"><app-icon name="lock" class="mut" /><input id="c-repetir" [type]="mostrarSenha() ? 'text' : 'password'" formControlName="repetir" autocomplete="new-password" /></div>
        @if (form.hasError('diferentes')) { <span class="hint">As duas senhas não conferem.</span> }</div>

      <button class="btn primary block" type="submit" [disabled]="enviando()">{{ enviando() ? 'Criando…' : 'Criar conta' }}</button>
      <p class="small mut center">Já tem conta? <a routerLink="/login">Entrar</a></p>
    </form>
  </section>
</div>`,
})
export class Cadastro {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  readonly form = inject(NonNullableFormBuilder).group(
    {
      nome: ['', Validators.required],
      email: ['', [Validators.required, Validators.email]],
      usuario: ['', [Validators.required, Validators.minLength(3), Validators.pattern(/^[A-Za-z0-9._-]+$/)]],
      senha: ['', [Validators.required, Validators.minLength(8)]],
      repetir: ['', Validators.required],
    },
    { validators: senhasIguais },
  );
  readonly erro = signal<string | null>(null);
  readonly enviando = signal(false);
  readonly mostrarSenha = signal(false);

  cadastrar(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      const c = this.form.controls;
      this.erro.set(
        Object.values(c).some((x) => x.hasError('required')) ? 'Preencha todos os campos.'
          : c.email.invalid ? 'E-mail inválido.'
          : c.usuario.invalid ? 'O usuário precisa de 3 a 60 caracteres, sem espaço nem acento.'
          : c.senha.invalid ? 'A senha precisa de pelo menos 8 caracteres.'
          : 'As duas senhas não conferem.',
      );
      return;
    }
    const v = this.form.getRawValue();
    this.enviando.set(true);
    this.erro.set(null);
    this.auth.cadastrar({ nome: v.nome.trim(), email: v.email.trim(), usuario: v.usuario.trim(), senha: v.senha }).subscribe({
      next: () => this.router.navigateByUrl('/inicio'),
      error: (e) => {
        this.enviando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
