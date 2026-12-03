import { HttpClient, HttpInterceptorFn, HttpParams } from '@angular/common/http';
import { Service, computed, inject, signal } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { Observable, catchError, map, throwError } from 'rxjs';
import { API_URL } from './api';

const CHAVE = 'pam-agro-token';

export interface Usuario {
  id: number;
  usuario: string;
  nome: string;
  email: string | null;
}

/** Login com o usuário único da loja. O token fica no navegador:
 * localStorage com "Manter conectado", sessionStorage sem. */
@Service()
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);

  readonly token = signal<string | null>(localStorage.getItem(CHAVE) ?? sessionStorage.getItem(CHAVE));
  readonly logado = computed(() => this.token() !== null);

  entrar(usuario: string, senha: string, manterConectado: boolean): Observable<void> {
    // OAuth2 do FastAPI: formulário com username e password.
    const corpo = new HttpParams().set('username', usuario).set('password', senha);
    return this.http.post<{ access_token: string }>(`${API_URL}/auth/login`, corpo).pipe(
      map(({ access_token }) => {
        (manterConectado ? localStorage : sessionStorage).setItem(CHAVE, access_token);
        this.token.set(access_token);
      }),
    );
  }

  sair(): void {
    localStorage.removeItem(CHAVE);
    sessionStorage.removeItem(CHAVE);
    this.token.set(null);
    this.router.navigateByUrl('/login');
  }

  eu(): Observable<Usuario> {
    return this.http.get<Usuario>(`${API_URL}/auth/eu`);
  }

  alterarPerfil(nome: string, email: string | null): Observable<Usuario> {
    return this.http.put<Usuario>(`${API_URL}/auth/eu`, { nome, email });
  }

  trocarSenha(senhaAtual: string, senhaNova: string): Observable<void> {
    return this.http.post<void>(`${API_URL}/auth/trocar-senha`, { senha_atual: senhaAtual, senha_nova: senhaNova });
  }
}

/** Coloca o token em toda chamada à API; resposta 401 manda de volta ao login. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.startsWith(API_URL)) return next(req);
  const auth = inject(AuthService);
  const token = auth.token();
  const comToken = token ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : req;
  return next(comToken).pipe(
    catchError((erro) => {
      if (erro.status === 401 && !req.url.endsWith('/auth/login')) auth.sair();
      return throwError(() => erro);
    }),
  );
};

/** Guarda das telas internas: sem login, vai para /login. */
export const exigeLogin: CanActivateFn = () =>
  inject(AuthService).logado() || inject(Router).parseUrl('/login');
