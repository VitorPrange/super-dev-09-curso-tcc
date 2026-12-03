import { Component, inject, signal } from '@angular/core';
import { AbstractControl, NonNullableFormBuilder, ReactiveFormsModule, ValidationErrors, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { AuthService } from '../../core/auth';
import { CodigoRecuperacao } from '../../shared/codigo-recuperacao';
import { Icon } from '../../shared/icon';

function senhasIguais(grupo: AbstractControl): ValidationErrors | null {
  const { senha, repetir } = grupo.value as { senha: string; repetir: string };
  return senha && repetir && senha !== repetir ? { diferentes: true } : null;
}

/** X2 — Cadastro do usuário único e da loja. Só abre quando o sistema ainda não tem usuário. */
@Component({
  selector: 'app-cadastro',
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
      <h1 class="big">Primeiro acesso.</h1>
      <p class="soft lead">Crie o usuário da loja. O PAM tem um usuário só: depois deste cadastro, a tela de cadastro some e fica só o "Entrar".</p>
      <ul class="col g16">
        <li><span class="tick"><app-icon name="check" [size]="14" [stroke]="2.4" /></span>Seus dados e os da loja</li>
        <li><span class="tick"><app-icon name="check" [size]="14" [stroke]="2.4" /></span>Um código para recuperar a senha</li>
        <li><span class="tick"><app-icon name="check" [size]="14" [stroke]="2.4" /></span>Depois: margem, categorias e a primeira nota</li>
      </ul>
    </div>
    <p class="soft small">Sistema interno · uso exclusivo da loja</p>
  </section>

  <section class="form-area">
    @if (codigo(); as c) {
      <div class="card form">
        <div class="col g6"><h1>Conta criada</h1><p class="mut">Este é o seu código de recuperação da senha.</p></div>
        <app-codigo-recuperacao [codigo]="c" />
        <label class="check small"><input type="checkbox" [checked]="anotado()" (change)="anotado.set(!anotado())" /> Anotei o código num lugar seguro</label>
        <button type="button" class="btn primary block" [disabled]="!anotado()" (click)="continuar()">Continuar para o PAM</button>
      </div>
    } @else {
      <form class="card form" [formGroup]="form" (ngSubmit)="cadastrar()" novalidate>
        <div class="col g6"><h1>Criar conta</h1><p class="mut">Todos os campos com * são obrigatórios.</p></div>
        @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" />{{ e }}</div> }

        <h2 class="small mut">Você</h2>
        <div class="field"><label for="c-nome">Seu nome *</label><div class="input"><input id="c-nome" formControlName="nome" autocomplete="name" maxlength="120" /></div></div>
        <div class="field"><label for="c-usuario">Usuário para entrar *</label><div class="input"><input id="c-usuario" formControlName="usuario" autocomplete="username" maxlength="60" aria-describedby="c-usuario-dica" /></div>
          <span class="hint" id="c-usuario-dica">De 3 a 60 caracteres: letras sem acento, números, ponto, hífen ou _.</span></div>
        <div class="field"><label for="c-email">E-mail</label><div class="input"><input id="c-email" type="email" formControlName="email" autocomplete="email" maxlength="120" /></div>
          <span class="hint">Opcional. Também serve para entrar.</span></div>
        <div class="field"><label for="c-senha">Senha * (mín. 8 caracteres)</label><div class="input"><input id="c-senha" type="password" formControlName="senha" autocomplete="new-password" /></div></div>
        <div class="field" [class.err]="form.hasError('diferentes')"><label for="c-repetir">Repita a senha *</label><div class="input"><input id="c-repetir" type="password" formControlName="repetir" autocomplete="new-password" /></div>
          @if (form.hasError('diferentes')) { <span class="hint">As duas senhas não conferem.</span> }</div>

        <h2 class="small mut">A loja</h2>
        <div class="field"><label for="c-loja">Nome da loja *</label><div class="input"><input id="c-loja" formControlName="nome_loja" autocomplete="organization" maxlength="120" /></div></div>
        <div class="field"><label for="c-cnpj">CNPJ</label><div class="input"><input id="c-cnpj" formControlName="cnpj" inputmode="numeric" maxlength="18" placeholder="00.000.000/0000-00" /></div>
          <span class="hint">Opcional agora. Serve para conferir o destinatário das notas.</span></div>

        <button class="btn primary block" type="submit" [disabled]="enviando()">{{ enviando() ? 'Criando…' : 'Criar conta e entrar' }}</button>
        <p class="small mut">Já tem usuário? <a routerLink="/login">Entrar</a></p>
      </form>
    }
  </section>
</div>`,
})
export class Cadastro {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  readonly form = inject(NonNullableFormBuilder).group(
    {
      nome: ['', Validators.required],
      usuario: ['', [Validators.required, Validators.minLength(3), Validators.pattern(/^[A-Za-z0-9._-]+$/)]],
      email: ['', Validators.email],
      senha: ['', [Validators.required, Validators.minLength(8)]],
      repetir: ['', Validators.required],
      nome_loja: ['', Validators.required],
      cnpj: [''],
    },
    { validators: senhasIguais },
  );
  readonly erro = signal<string | null>(null);
  readonly enviando = signal(false);
  readonly codigo = signal<string | null>(null);
  readonly anotado = signal(false);

  cadastrar(): void {
    const v = this.form.getRawValue();
    const cnpj = v.cnpj.replace(/\D/g, '');
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      const c = this.form.controls;
      this.erro.set(
        c.usuario.hasError('pattern') || c.usuario.hasError('minlength') ? 'O usuário precisa de 3 a 60 caracteres, sem espaço nem acento.'
          : c.senha.hasError('minlength') ? 'A senha precisa de pelo menos 8 caracteres.'
          : this.form.hasError('diferentes') ? 'As duas senhas não conferem.'
          : c.email.invalid ? 'E-mail inválido.'
          : 'Preencha os campos obrigatórios.',
      );
      return;
    }
    if (cnpj && cnpj.length !== 14) return this.erro.set('O CNPJ tem 14 dígitos.');
    this.enviando.set(true);
    this.erro.set(null);
    this.auth
      .cadastrar({ usuario: v.usuario.trim(), nome: v.nome.trim(), email: v.email.trim() || null, senha: v.senha, nome_loja: v.nome_loja.trim(), cnpj_loja: cnpj || null })
      .subscribe({
        next: (codigo) => this.codigo.set(codigo),
        error: (e) => {
          this.enviando.set(false);
          this.erro.set(mensagemDeErro(e));
        },
      });
  }

  continuar(): void {
    this.router.navigateByUrl('/inicio');
  }
}
