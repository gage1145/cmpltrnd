class SnowflakeReadOnlyRouter:
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if db == 'snowflake':
            return False
        return None
