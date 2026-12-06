"""Consumidor de confirmação GET + POST real usado pelas regressões autorizadas."""
from html.parser import HTMLParser

class CamposConfirmacao(HTMLParser):
    def __init__(self):super().__init__();self.campos = {}
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'input' and attrs.get('type') == 'hidden' and attrs.get('name'):
            self.campos[attrs['name']] = attrs.get('value', '')

async def excluir_com_csrf(client, path, **kwargs):
    previa = await client.get(path, **kwargs)
    if previa.status_code != 200:
        return previa  # GET bloqueado por posse/pago/perfil não oferece exclusão.
    campos = CamposConfirmacao();campos.feed(previa.text)
    if 'csrf_token' not in campos.campos:
        raise AssertionError('Confirmação não publicou csrf_token.')
    return await client.post(path, data=campos.campos, **kwargs)
