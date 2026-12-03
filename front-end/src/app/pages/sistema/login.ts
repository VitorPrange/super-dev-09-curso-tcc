import { Component, inject, input, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { AuthService } from '../../core/auth';
import { Icon } from '../../shared/icon';

/** X1 — Login real (TCC 2). `estado` = 'erro' mantém a variação estática do TCC 1. */
@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule, RouterLink, Icon],
  templateUrl: './login.html',
  styleUrl: './login.scss',
})
export class Login {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  readonly estado = input<string>();

  readonly form = inject(NonNullableFormBuilder).group({
    usuario: ['', Validators.required],
    senha: ['', Validators.required],
    manter: [true],
  });
  readonly erro = signal<string | null>(null);
  readonly enviando = signal(false);
  readonly mostrarSenha = signal(false);

  entrar(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.erro.set('Preencha o usuário e a senha.');
      return;
    }
    const { usuario, senha, manter } = this.form.getRawValue();
    this.enviando.set(true);
    this.erro.set(null);
    this.auth.entrar(usuario.trim(), senha, manter).subscribe({
      next: () => this.router.navigateByUrl('/inicio'),
      error: (e) => {
        this.enviando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
