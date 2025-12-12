from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    return dictionary.get(key, 0)


@register.filter
def remove_filter(query_string, filter_name):
    """Supprime un filtre de l'URL"""
    from urllib.parse import parse_qs, urlencode
    params = parse_qs(query_string)
    params.pop(filter_name, None)
    return urlencode(params, doseq=True)

@register.filter
def remove_filter_value(query_string, arg):
    """
    Supprime une valeur spécifique d'un filtre.
    Usage: {{ query_string|remove_filter_value:"filter_name:value" }}
    """
    from urllib.parse import parse_qs, urlencode
    filter_name, value = arg.split(':')
    params = parse_qs(query_string)
    
    if filter_name in params:
        values = params[filter_name]
        if isinstance(values, list):
            params[filter_name] = [v for v in values if str(v) != str(value)]
            # Si la liste devient vide, supprimer complètement le filtre
            if not params[filter_name]:
                params.pop(filter_name, None)
        else:
            params.pop(filter_name, None)
    
    return urlencode(params, doseq=True)