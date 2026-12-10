"""
Accès au modèle de langage pour l'assistant web.

Il a SES PROPRES clés Groq (``ENTERPRISE_GROQ_API_KEYS="cle1,cle2"``) : il ne consomme jamais les quotas de
l'application mobile, et réciproquement. Quand une clé atteint sa limite, la demande passe à la suivante ; si toutes
sont limitées sur un modèle, un modèle de repli est essayé. Le reste (délais, disjoncteurs, journal d'usage) vient de
``apps.ai_assistant.llm``.
"""
from dataclasses import dataclass

from django.conf import settings

from apps.ai_assistant import llm

PROVIDER = 'groq-web'
JSON_FEATURE = 'web_json'      # réponse attendue sous forme d'un objet JSON
READ_FEATURE = 'web_document'  # lecture d'une photo de document


@dataclass(frozen=True)
class _Unit(llm.Unit):
    @property
    def credential_scope(self):
        # Chez Groq, les quotas sont comptés par clé ET par modèle : une limite sur un modèle ne bloque pas les autres
        return f"{self.provider}#{self.credential}/{self.model}:quota"


class WebGroqProvider(llm.GroqProvider):
    name = PROVIDER

    def credentials(self):
        return list(getattr(settings, 'ENTERPRISE_GROQ_API_KEYS', None) or [])

    def models(self, request):
        if request.image_base64:
            return [settings.GROQ_VISION_MODEL]
        return list(settings.ENTERPRISE_GROQ_MODELS)

    def units(self, request):
        # Chaque modèle est tenté avec toutes les clés avant de passer au suivant
        count = len(self.credentials())
        return [_Unit(self.name, index, model) for model in self.models(request) for index in range(count)]

    def complete(self, unit, request, timeout):
        content = request.prompt
        if request.image_base64:
            content = [
                {'type': 'text', 'text': request.prompt},
                {'type': 'image_url', 'image_url': {'url': f"data:{request.image_mime};base64,{request.image_base64}"}},
            ]
        payload = {
            'model': unit.model,
            'messages': [{'role': 'system', 'content': request.system}, {'role': 'user', 'content': content}],
            'temperature': request.temperature,
            'max_tokens': request.max_tokens,
        }
        # Le raisonnement interne consommerait le quota par minute : il est coupé ou réduit au minimum
        if unit.model.startswith('qwen/'):
            payload['reasoning_effort'] = 'none'
        elif unit.model.startswith('openai/gpt-oss'):
            payload['reasoning_effort'] = 'low'
        if request.feature == JSON_FEATURE:
            payload['response_format'] = {'type': 'json_object'}
        data = llm._post(
            self.URL,
            headers={'Authorization': f"Bearer {self.credentials()[unit.credential]}", 'Content-Type': 'application/json'},
            payload=payload,
            timeout=timeout,
        )
        try:
            text = data['choices'][0]['message']['content']
        except (KeyError, IndexError, TypeError) as exc:
            raise llm.ProviderError(llm.BAD_RESPONSE, 'structure inattendue') from exc
        usage = data.get('usage') or {}
        return llm.Completion(text or '', usage.get('prompt_tokens'), usage.get('completion_tokens'))


class WebOrchestrator(llm.LLMOrchestrator):
    def __init__(self, providers=None, **kwargs):
        super().__init__(providers=providers if providers is not None else {PROVIDER: WebGroqProvider()}, **kwargs)

    def _ordered(self, request):
        return list(self.providers.values())


_orchestrator = None


def set_orchestrator(orchestrator):
    """Remplace l'orchestrateur (tests) ; ``None`` rétablit celui par défaut."""
    global _orchestrator
    _orchestrator = orchestrator


def configured():
    return bool(getattr(settings, 'ENTERPRISE_GROQ_API_KEYS', None))


def generate(request, budget=None):
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = WebOrchestrator()
    # Pas de ``user`` : la limite quotidienne de l'application mobile ne concerne pas ces clés (le nombre de
    # questions est borné par la limite de débit de la vue)
    return _orchestrator.generate(request, user=None, budget=budget)
