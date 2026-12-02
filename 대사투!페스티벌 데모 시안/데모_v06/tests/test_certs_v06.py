"""이 컴퓨터의 파이썬이 인증서 목록을 모르면(python.org 설치본) 밖으로 보내는 HTTPS 가 모두 실패한다. 서버가 켜질 때 채운다."""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import server_v06 as server


class CertTests(unittest.TestCase):
    def test_fills_cert_file_when_python_has_none(self):
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(server.ssl, 'get_default_verify_paths', return_value=SimpleNamespace(cafile=None, capath=None)):
            server.ensure_certs()
            self.assertTrue(os.environ.get('SSL_CERT_FILE'))
            self.assertTrue(Path(os.environ['SSL_CERT_FILE']).is_file())

    def test_keeps_existing_setting(self):
        with patch.dict(os.environ, {'SSL_CERT_FILE': '/my/certs.pem'}, clear=True):
            server.ensure_certs()
            self.assertEqual(os.environ['SSL_CERT_FILE'], '/my/certs.pem')

    def test_leaves_working_python_alone(self):
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(server.ssl, 'get_default_verify_paths', return_value=SimpleNamespace(cafile='/etc/ok.pem', capath=None)), \
                patch.object(server.os.path, 'exists', return_value=True):
            server.ensure_certs()
            self.assertNotIn('SSL_CERT_FILE', os.environ)


if __name__ == '__main__':
    unittest.main()
