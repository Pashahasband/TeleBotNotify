from pythonforandroid.recipe import PythonRecipe


class MagicFilterRecipe(PythonRecipe):
    version = "1.0.12"
    url = "https://pypi.org/packages/source/m/magic-filter/magic_filter-{version}.tar.gz"
    site_packages_name = "magic_filter"
    call_hostpython_via_targetpython = False


recipe = MagicFilterRecipe()
