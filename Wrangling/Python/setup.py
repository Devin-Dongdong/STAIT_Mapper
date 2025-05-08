from distutils.core import setup

setup(
    name='STAIT',
    version='0.1',
    packages=['stait', 'stait.wrangling'],
    url='https://gitlab.sitcore.net/VisualSearch/STAIT',
    author='Mike Nonte',
    author_email='mnonte@dcscorp.com',
    install_requires=['pandas','numpy','pyxdf','scipy','pyarrow'],
    description='Tools for wrangling, processing, and analyzing timeseries data'
)
