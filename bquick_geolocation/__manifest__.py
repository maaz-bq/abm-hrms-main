# Copyright 2026
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

{
    'name': 'Bquick Geolocation',
    'summary': 'Shared reverse geocoding (Nominatim / Google + Places) and helpers',
    'version': '18.0.1.1.0',
    'category': 'Technical',
    'author': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': ['base', 'web', 'queue_job'],
    'external_dependencies': {
        'python': ['requests', 'cryptography'],
    },
    'data': [
        'security/ir.model.access.csv',
        'views/res_company_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'bquick_geolocation/static/lib/leaflet/leaflet.css',
            'bquick_geolocation/static/lib/leaflet/leaflet.js',
            'bquick_geolocation/static/lib/leaflet/leaflet.polylineDecorator.js',
            'bquick_geolocation/static/src/scss/map.scss',
            'bquick_geolocation/static/src/js/map_client_action.js',
        ],
    },
    'qweb': [
        'static/src/xml/map_client_action.xml',
    ],
    'installable': True,
    'application': False,
}
