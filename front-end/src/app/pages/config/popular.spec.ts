import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Popular } from './popular';

const URL = '/api/sistema/demonstracao';

describe('Popular', () => {
  async function abrir(tem_planilha: boolean) {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    const http = TestBed.inject(HttpTestingController);
    const tela = TestBed.createComponent(Popular);
    tela.detectChanges();
    http.expectOne(URL).flush({ tem_planilha });
    await tela.whenStable();
    const el = tela.nativeElement as HTMLElement;
    const clicar = async (texto: string) => {
      [...el.querySelectorAll('button')].find((b) => b.textContent?.includes(texto))!.click();
      await tela.whenStable();
    };
    return { http, tela, el, clicar };
  }

  it('só grava depois de confirmar e mostra o resultado', async () => {
    const { http, tela, el, clicar } = await abrir(true);
    await clicar('Popular');
    http.expectNone({ method: 'POST', url: URL });
    await clicar('Popular agora');
    http.expectOne({ method: 'POST', url: URL }).flush({ criados: 7, ja_existiam: 2, ignorados: 1 });
    tela.detectChanges();
    http.expectOne({ method: 'GET', url: URL }).flush({ tem_planilha: true });
    await tela.whenStable();
    expect(el.textContent).toContain('7 produtos cadastrados');
  });

  it('só limpa depois de confirmar e diz onde está o backup', async () => {
    const { http, el, tela, clicar } = await abrir(true);
    await clicar('Limpar');
    http.expectNone('/api/sistema/limpar');
    await clicar('Apagar tudo');
    http.expectOne({ method: 'POST', url: '/api/sistema/limpar' }).flush({ backup: 'copia.sql.gz' });
    await tela.whenStable();
    expect(el.textContent).toContain('copia.sql.gz');
  });

  it('sem planilha guardada, pede o arquivo', async () => {
    const { el } = await abrir(false);
    expect([...el.querySelectorAll('button')].map((b) => b.textContent?.trim())).toEqual(['Limpar']);
    expect(el.textContent).toContain('Escolher a planilha e popular');
  });
});
