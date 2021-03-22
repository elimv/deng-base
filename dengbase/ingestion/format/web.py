from typing import Any, Dict


class WebApiConfig:
    def __init__(self, name: str, config: Dict[str, Any], endpoint_type: str):

        self._type = endpoint_type
        self._name = name

        if endpoint_type == "target":
            raise ValueError("Web api currently is not supported as a target in the pipeline")

        self._required = {"url"}
        self._optional = {"params", "dependency", "field_name"}
        self._properties: Dict[str, str] = {}

        for property_name in self._required:
            if property_name not in config[endpoint_type]:
                raise ValueError(f"{property_name} is required and must be configured.")
            self._properties[property_name] = config[endpoint_type][property_name]

        for property_name in self._optional:
            if property_name in config[endpoint_type]:
                self._properties[property_name] = config[endpoint_type][property_name]

    @property
    def name(self):
        return self._name

    @property
    def endpoint_type(self):
        return self._type

    @property
    def url(self):
        return self._properties["url"]

    @property
    def params(self):
        return self._properties["params"] if "params" in self._properties else None

    @property
    def dependency(self):
        return self._properties["dependency"] if "dependency" in self._properties else None

    @property
    def field_name(self):
        return self._properties["field_name"] if "field_name" in self._properties else None
