"""Transporte WhatsApp com HTTPX simulado, sem banco/lifespan/rede real."""
import json
import unittest
from unittest.mock import patch
import httpx
import test_auth_access as base

setUpModule = base.setUpModule
PHONE = '5500000000001'
MESSAGE = 'Mensagem fictícia exclusiva dos testes'
MARKER = 'segredo-ficticio-que-nao-pode-aparecer-em-log'


class WhatsAppTransportTests(unittest.IsolatedAsyncioTestCase):
    async def call(self, status=200, failure=None, legacy=False):
        from app.services import whatsapp_service as service
        requests = []
        async def handler(request):
            requests.append(request)
            if failure:
                raise failure(MARKER, request=request)
            return httpx.Response(status, text=MARKER)
        real_client = httpx.AsyncClient
        def client_factory(**kwargs):
            self.assertEqual(kwargs['timeout'], 30.0)
            return real_client(transport=httpx.MockTransport(handler), **kwargs)
        with patch.object(service.httpx, 'AsyncClient', side_effect=client_factory), self.assertLogs(
                'app.services.whatsapp_service', level='INFO') as logs:
            function = service.enviar_mensagem_automatica if legacy else service.enviar_mensagem_detalhada
            result = await function(PHONE, MESSAGE)
        self.assertEqual(len(requests), 1)  # O transporte nunca repete por conta própria.
        output = '\n'.join(logs.output)
        for private in (PHONE, MESSAGE, MARKER, 'apikey', 'http://whatsapp.invalid'):
            self.assertNotIn(private, output)
        return result, requests[0]

    async def test_accepted_statuses_preserve_payload_and_boolean_contract(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp
        for status in (200, 201, 202):
            with self.subTest(status=status):
                result, request = await self.call(status)
                self.assertIs(result.estado, EstadoEnvioWhatsApp.ACEITO)
                self.assertTrue(result.aceito)
                self.assertFalse(result.retentativa_segura)
                self.assertEqual(result.status_http, status)
                self.assertEqual(request.url.path, '/message/sendText/teste')
                self.assertEqual(json.loads(request.content), {
                    'number': PHONE, 'textMessage': {'text': MESSAGE},
                    'options': {'presence': 'composing'}})
                self.assertEqual(request.headers['apikey'], 'sem-credencial-real')
                value, _ = await self.call(status, legacy=True)
                self.assertIs(value, True)

    async def test_http_rejections_are_terminal_without_automatic_retry(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp
        for status in (400, 401, 403, 404, 409, 429):
            with self.subTest(status=status):
                result, _ = await self.call(status)
                self.assertIs(result.estado, EstadoEnvioWhatsApp.REJEITADO)
                self.assertFalse(result.retentativa_segura)
                self.assertIs((await self.call(status, legacy=True))[0], False)

    async def test_server_failure_redirect_and_other_statuses_remain_uncertain(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp
        for status in (204, 301, 500, 502, 503):
            with self.subTest(status=status):
                result, _ = await self.call(status)
                self.assertIs(result.estado, EstadoEnvioWhatsApp.INCERTO)
                self.assertFalse(result.retentativa_segura)
                self.assertIs((await self.call(status, legacy=True))[0], False)

    async def test_connection_and_pool_failures_are_known_before_sending(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp
        for error in (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout):
            with self.subTest(error=error.__name__):
                result, _ = await self.call(failure=error)
                self.assertIs(result.estado, EstadoEnvioWhatsApp.NAO_ENVIADO)
                self.assertTrue(result.retentativa_segura)
                self.assertIs((await self.call(failure=error, legacy=True))[0], False)

    async def test_read_write_and_protocol_errors_do_not_allow_blind_retry(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp
        for error in (httpx.ReadTimeout, httpx.WriteTimeout, httpx.ReadError,
                      httpx.WriteError, httpx.RemoteProtocolError):
            with self.subTest(error=error.__name__):
                result, _ = await self.call(failure=error)
                self.assertIs(result.estado, EstadoEnvioWhatsApp.INCERTO)
                self.assertFalse(result.retentativa_segura)
                self.assertIs((await self.call(failure=error, legacy=True))[0], False)

    async def test_unexpected_failure_is_generic_and_uncertain(self):
        from app.services import whatsapp_service as service
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp
        with patch.object(service.httpx, 'AsyncClient', side_effect=RuntimeError(MARKER)), self.assertLogs(
                'app.services.whatsapp_service', level='INFO') as logs:
            result = await service.enviar_mensagem_detalhada(PHONE, MESSAGE)
        self.assertIs(result.estado, EstadoEnvioWhatsApp.INCERTO)
        self.assertEqual(result.codigo_erro, 'erro_inesperado')
        self.assertNotIn(MARKER, str(logs.output))

    async def test_client_close_failure_cannot_turn_accepted_request_into_safe_retry(self):
        from app.services import whatsapp_service as service
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp
        class SimulatedClient:
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                raise httpx.ConnectError(MARKER)
            async def post(self, *args, **kwargs):
                return httpx.Response(201)
        with patch.object(service.httpx, 'AsyncClient', return_value=SimulatedClient()):
            result = await service.enviar_mensagem_detalhada(PHONE, MESSAGE)
        self.assertIs(result.estado, EstadoEnvioWhatsApp.ACEITO)
        self.assertFalse(result.retentativa_segura)

    async def test_failure_outside_post_is_conservatively_uncertain(self):
        from app.services import whatsapp_service as service
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp
        with patch.object(service.httpx, 'AsyncClient', side_effect=httpx.ConnectError(MARKER)):
            result = await service.enviar_mensagem_detalhada(PHONE, MESSAGE)
        self.assertIs(result.estado, EstadoEnvioWhatsApp.INCERTO)
        self.assertFalse(result.retentativa_segura)

    async def test_result_refuses_raw_errors_and_retry_of_uncertain_state(self):
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp, ResultadoEnvioWhatsApp
        with self.assertRaises(ValueError):
            ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, MARKER)
        with self.assertRaises(ValueError):
            ResultadoEnvioWhatsApp(EstadoEnvioWhatsApp.INCERTO, retentativa_segura=True)

    async def test_evolution_v2_payloads_para_texto_e_imagem(self):
        import os
        from app.services import whatsapp_service as service
        from app.services.resultado_whatsapp import EstadoEnvioWhatsApp

        requests = []

        async def handler(request):
            requests.append(request)
            return httpx.Response(201, text='ok')

        real_client = httpx.AsyncClient
        with patch.dict(os.environ, {'EVOLUTION_API_VERSION': 'v2'}), patch.object(
            service.httpx,
            'AsyncClient',
            side_effect=lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
        ):
            res_txt = await service.enviar_mensagem_detalhada(PHONE, MESSAGE)
            res_img = await service.enviar_imagem_detalhada(
                PHONE, b'pngbytes', 'Legenda teste', nome_arquivo='oferta.png'
            )

        self.assertIs(res_txt.estado, EstadoEnvioWhatsApp.ACEITO)
        self.assertEqual(requests[0].url.path, '/message/sendText/teste')
        self.assertEqual(json.loads(requests[0].content), {'number': PHONE, 'text': MESSAGE})

        self.assertIs(res_img.estado, EstadoEnvioWhatsApp.ACEITO)
        self.assertEqual(requests[1].url.path, '/message/sendMedia/teste')
        body_img = json.loads(requests[1].content)
        self.assertEqual(body_img['number'], PHONE)
        self.assertEqual(body_img['mediatype'], 'image')
        self.assertEqual(body_img['caption'], 'Legenda teste')
        self.assertEqual(body_img['fileName'], 'oferta.png')
        self.assertNotIn('mediaMessage', body_img)
