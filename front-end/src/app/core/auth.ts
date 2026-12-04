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

export interface Cadastro {
  nome: string;
  usuario: string;
  email: string;
  senha: string;
}

/** Entrar, criar conta e recuperar a senha. O token fica no navegador:
 * com "Manter conectado", fica no localStorage (sobrevive a fechar o navegador) e o servidor dá 30 dias;
 * sem, fica no sessionStorage (some ao fechar) e vale 8 horas. */
@Service()
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);

  readonly token = signal<string | null>(localStorage.getItem(CHAVE) ?? sessionStorage.getItem(CHAVE));
  readonly logado = computed(() => this.token() !== null);

  entrar(usuario: string, senha: string, manterConectado: boolean): Observable<void> {
    // OAuth2 do FastAPI: formulário com username e password.
    const corpo = new HttpParams().set('username', usuario).set('password', senha).set('manter', manterConectado);
    return this.http.post<{ access_token: string }>(`${API_URL}/auth/login`, corpo).pipe(
      map(({ access_token }) => this.guardar(access_token, manterConectado)),
    );
  }

  /** Criar conta: cria e já entra. */
  cadastrar(dados: Cadastro): Observable<void> {
    return this.http
      .post<{ access_token: string }>(`${API_URL}/auth/cadastro`, dados)
      .pipe(map(({ access_token }) => this.guardar(access_token, true)));
  }

  /** "Esqueci minha senha": pede o link por e-mail. A resposta não diz se o e-mail tem conta. */
  esqueciSenha(email: string): Observable<string> {
    return this.http.post<{ mensagem: string }>(`${API_URL}/auth/esqueci-senha`, { email }).pipe(map((r) => r.mensagem));
  }

  conferirLink(token: string): Observable<{ valido: boolean; usuario: string | null }> {
    return this.http.get<{ valido: boolean; usuario: string | null }>(`${API_URL}/auth/redefinir-senha`, { params: { token } });
  }

  redefinirSenha(token: string, senhaNova: string): Observable<string> {
    return this.http
      .post<{ mensagem: string }>(`${API_URL}/auth/redefinir-senha`, { token, senha_nova: senhaNova })
      .pipe(map((r) => r.mensagem));
  }

  private guardar(token: string, manterConectado: boolean): void {
    (manterConectado ? localStorage : sessionStorage).setItem(CHAVE, token);
    this.token.set(token);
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

  alterarPerfil(nome: string, email: string): Observable<Usuario> {
    return this.http.put<Usuario>(`${API_URL}/auth/eu`, { nome, email });
  }

  /** Troca a senha. As outras sessões caem; esta recebe um token novo e continua. */
  trocarSenha(senhaAtual: string, senhaNova: string): Observable<void> {
    return this.http
      .post<{ access_token: string }>(`${API_URL}/auth/trocar-senha`, { senha_atual: senhaAtual, senha_nova: senhaNova })
      .pipe(map(({ access_token }) => this.guardar(access_token, localStorage.getItem(CHAVE) !== null)));
  }
}

const PUBLICAS = ['/auth/login', '/auth/cadastro', '/auth/esqueci-senha', '/auth/redefinir-senha'];

/** Coloca o token em toda chamada à API; resposta 401 manda de volta ao login. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.startsWith(API_URL)) return next(req);
  const auth = inject(AuthService);
  const token = auth.token();
  const comToken = token ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : req;
  return next(comToken).pipe(
    catchError((erro) => {
      if (erro.status === 401 && !PUBLICAS.some((p) => req.url.endsWith(p))) auth.sair();
      return throwError(() => erro);
    }),
  );
};

/** Guarda das telas internas: sem login, vai para /login. */
export const exigeLogin: CanActivateFn = () =>
  inject(AuthService).logado() || inject(Router).parseUrl('/login');

/** Entrar, Criar conta e senha: quem já está logado vai direto ao Início. */
export const paraEntrar: CanActivateFn = () =>
  !inject(AuthService).logado() || inject(Router).parseUrl('/inicio');
