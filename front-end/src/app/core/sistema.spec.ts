import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { DOCUMENT } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { SistemaService } from './sistema';

const sistema = (fase: string, extra: object = {}) => ({
  instalado: true, versao: '1.0.0', backup: {},
  atualizacao: { nova_versao: '1.0.1', fase, progresso: 40, erro: null, ultimo_resultado: null, ...extra },
});
const saude = (versao: string, nova: string | null = null) => ({ app: 'pam-agro', versao, nova_versao: nova });

describe('SistemaService', () => {
  let http: HttpTestingController;
  let servico: SistemaService;
  const reload = vi.fn();

  beforeEach(() => {
    vi.useFakeTimers();
    reload.mockClear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: DOCUMENT, useValue: { defaultView: { location: { reload } }, querySelectorAll: () => [] } }],
    });
    http = TestBed.inject(HttpTestingController);
    servico = TestBed.inject(SistemaService);
    http.expectOne('/api/health').flush(saude('1.0.0', '1.0.1'));
  });
  afterEach(() => vi.useRealTimers());

  const comecar = () => {
    servico.atualizar();
    http.expectOne('/api/sistema/atualizar').flush(sistema('baixando'));
    vi.advanceTimersByTime(2000);
  };

  it('avisa da versão nova e recarrega quando o servidor volta atualizado', () => {
    expect(servico.novaVersao()).toBe('1.0.1');
    comecar();
    http.expectOne('/api/health').flush(saude('1.0.0'));
    http.expectOne('/api/sistema').flush(sistema('baixando'));
    expect(servico.andamento()).toContain('40%');
    vi.advanceTimersByTime(2000);
    http.expectOne('/api/health').error(new ProgressEvent('error')); // servidor sendo trocado
    expect(servico.andamento()).toContain('Instalando');
    vi.advanceTimersByTime(2000);
    http.expectOne('/api/health').flush(saude('1.0.1'));
    expect(reload).toHaveBeenCalledOnce();
  });

  it('mostra o motivo quando o servidor volta na mesma versão', () => {
    comecar();
    http.expectOne('/api/health').flush(saude('1.0.0'));
    http.expectOne('/api/sistema').flush(sistema('parado', { ultimo_resultado: { ok: false, versao: '1.0.1', mensagem: 'Voltou para a 1.0.0.' } }));
    expect(servico.atualizando()).toBe(false);
    expect(servico.erro()).toBe('Voltou para a 1.0.0.');
    expect(reload).not.toHaveBeenCalled();
  });

  it('não fica preso para sempre se o servidor não volta', () => {
    comecar();
    for (let i = 0; i < 500; i++) {
      http.match('/api/health').forEach((r) => r.error(new ProgressEvent('error')));
      vi.advanceTimersByTime(2000);
    }
    expect(servico.andamento()).toContain('abra o Pet Agro pelo ícone');
  });
});
