import { HttpClient, HttpInterceptorFn, HttpParams } from '@angular/common/http';
import { Service, computed, inject, signal } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { Observable, catchError, map, of, throwError } from 'rxjs';
import { API_URL } from './api';

const CHAVE = 'pam-agro-token';

export interface Usuario {
  id: number;
  usuario: string;
  nome: string;
  email: string | null;
  tem_codigo_recuperacao: boolean;
}

export interface Cadastro {
  usuario: string;
  nome: string;
  email: string | null;
  senha: string;
  nome_loja: string;
  cnpj_loja: string | null;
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
      map(({ access_token }) => this.guardar(access_token, manterConectado)),
    );
  }

  /** Sem login: o sistema já tem o usuário único? */
  situacao(): Observable<{ tem_usuario: boolean }> {
    return this.http.get<{ tem_usuario: boolean }>(`${API_URL}/auth/situacao`);
  }

  /** X2: cria o usuário único e já entra. Devolve o código de recuperação (mostrado uma vez). */
  cadastrar(dados: Cadastro): Observable<string> {
    return this.http.post<{ access_token: string; codigo_recuperacao: string }>(`${API_URL}/auth/cadastro`, dados).pipe(
      map(({ access_token, codigo_recuperacao }) => {
        this.guardar(access_token, true);
        return codigo_recuperacao;
      }),
    );
  }

  /** "Esqueci minha senha": troca a senha com o código. Devolve o código novo. */
  recuperar(usuario: string, codigo: string, senhaNova: string): Observable<string> {
    return this.http
      .post<{ codigo_recuperacao: string }>(`${API_URL}/auth/recuperar`, { usuario, codigo, senha_nova: senhaNova })
      .pipe(map((r) => r.codigo_recuperacao));
  }

  novoCodigo(senhaAtual: string): Observable<string> {
    return this.http
      .post<{ codigo_recuperacao: string }>(`${API_URL}/auth/codigo-recuperacao`, { senha_atual: senhaAtual })
      .pipe(map((r) => r.codigo_recuperacao));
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

  alterarPerfil(nome: string, email: string | null): Observable<Usuario> {
    return this.http.put<Usuario>(`${API_URL}/auth/eu`, { nome, email });
  }

  trocarSenha(senhaAtual: string, senhaNova: string): Observable<void> {
    return this.http.post<void>(`${API_URL}/auth/trocar-senha`, { senha_atual: senhaAtual, senha_nova: senhaNova });
  }
}

const PUBLICAS = ['/auth/login', '/auth/cadastro', '/auth/recuperar', '/auth/situacao'];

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

/** Login e "Esqueci minha senha": já logado vai ao Início; sistema sem usuário vai ao cadastro. */
export const paraEntrar: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  if (auth.logado()) return router.parseUrl('/inicio');
  return auth.situacao().pipe(
    map((s) => s.tem_usuario || router.parseUrl('/cadastro')),
    catchError(() => of(true)), // API fora do ar: mostra o login, que dá o erro ao tentar entrar
  );
};

/** Cadastro: só enquanto o sistema não tem usuário. */
export const paraCadastro: CanActivateFn = () => {
  const router = inject(Router);
  return inject(AuthService).situacao().pipe(
    map((s) => !s.tem_usuario || router.parseUrl('/login')),
    catchError(() => of(true)),
  );
};
