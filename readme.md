# fjson

file io-based json parser

## cli

```sh
fjson file.json       # parse file
fjson -               # parse stdin  
echo '{"a":1}' | fjson -
```

## python

```py
from fjson import FJson
import io

with FJson(io.StringIO('{"key": "value"}')) as obj:
    print(obj["key"])
```

## todo
- clip context in error message to 1 line
