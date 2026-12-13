import pytest

from talk_to_data_slackbot.guardrails.code import check_code
from talk_to_data_slackbot.guardrails.violations import GuardrailViolation

GOOD = '''import pandas as pd
from datetime import datetime, timedelta
sql_query = """
SELECT COUNT(*) AS n FROM subscriptions
"""
df = execute_sql_query(sql_query)
value = df.loc[0, 'n']
result = {'type': 'number', 'value': value}
'''

BAD = [
    "import os\nresult = {'type': 'string', 'value': os.environ['X']}",
    "from os import environ",
    "import subprocess",
    "import socket",
    "x = __import__('os')",
    "open('/etc/passwd').read()",
    "eval('1+1')",
    "exec('print(1)')",
    "import pandas as pd\npd.read_csv('/etc/passwd')",
    "df.to_csv('out.csv')",
    "x = ().__class__.__bases__",
    "getattr(pd, 'read_csv')('x')",
    "plt.savefig('x.png')",
    "os.environ",
    # bypasses found in the final review
    "import pandas as pd\nresult = pd.io.common.os.environ",
    "result = '{0.__init__.__globals__[os].environ}'.format(df)",
    "result = '{}'.format_map({})",
    "import numpy as np\nnp.genfromtxt('/etc/passwd', dtype=str)",
    "import numpy as np\nnp.fromregex('f', 'x', 'S')",
    "import numpy as np\nnp.savez('x', a=1)",
    "import numpy as np\nnp.memmap('x')",
    "import pandas as pd\npd.eval('1+1')",
    "df.query('a > 1')",
    "import pandas as pd\npd.util.testing",
    "import pandas as pd\npd.compat.sys",
    "import pandas as pd\npd.core.common",
    "import numpy as np\nnp.lib.npyio",
    "import numpy as np\nnp.ctypeslib",
    "x = f'{df.__class__}'",
    "df._data",
]


def test_normal_generated_code_passes():
    check_code(GOOD)


@pytest.mark.parametrize("code", BAD)
def test_dangerous_code_rejected(code):
    with pytest.raises(GuardrailViolation):
        check_code(code)


def test_syntax_error_rejected():
    with pytest.raises(GuardrailViolation):
        check_code("def (:")


GOOD_ANALYSIS = '''import pandas as pd
import numpy as np
sql_query = """SELECT plan, COUNT(*) AS n FROM subscriptions GROUP BY plan"""
df = execute_sql_query(sql_query)
df["share"] = (df["n"] / df["n"].sum() * 100).round(2)
top = df.sort_values("n", ascending=False).iloc[0]
other = pd.merge(df, df, on="plan").groupby("plan")["n_x"].sum().reset_index()
df["d"] = pd.to_datetime("2026-01-01")
rows = df.to_dict()
result = {"type": "string", "value": f"{top['plan']} has {int(top['n']):,} ({top['share']}%)."}
'''


def test_normal_pandas_analysis_still_passes():
    check_code(GOOD_ANALYSIS)
